import torch
import torch.nn as nn
from torchvision import transforms
import cv2
import numpy as np
from scipy import signal
from scipy.fft import fft, fftfreq
import logging

logger = logging.getLogger(__name__)

class RPPGEngine:
    def __init__(self, device):
        self.device = device
        self.pos_model = None
        self.chrominance_model = None
        self._load_models()

    def _load_models(self):
        """Load POS and Chrominance rPPG models"""
        try:
            # POS (Plane-Orthogonal-to-Skin) model
            self.pos_model = self._create_pos_model()

            # Chrominance-based model
            self.chrominance_model = self._create_chrominance_model()

            # Move to device
            self.pos_model = self.pos_model.to(self.device)
            self.chrominance_model = self.chrominance_model.to(self.device)

            self.pos_model.eval()
            self.chrominance_model.eval()

            logger.info("rPPG models loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load rPPG models: {e}")

    def _create_pos_model(self) -> nn.Module:
        """Create POS (Plane-Orthogonal-to-Skin) model"""
        class POSModel(nn.Module):
            def __init__(self):
                super().__init__()
                self.temporal_conv = nn.Sequential(
                    nn.Conv1d(3, 32, kernel_size=5, padding=2),
                    nn.ReLU(),
                    nn.Conv1d(32, 64, kernel_size=5, padding=2),
                    nn.ReLU(),
                    nn.Conv1d(64, 32, kernel_size=5, padding=2),
                    nn.ReLU(),
                    nn.AdaptiveAvgPool1d(1)
                )

                self.regressor = nn.Linear(32, 1)  # Pulse signal

            def forward(self, x):
                # x: (batch, channels, time)
                x = self.temporal_conv(x)
                x = x.view(x.size(0), -1)
                x = self.regressor(x)
                return x

        return POSModel()

    def _create_chrominance_model(self) -> nn.Module:
        """Create chrominance-based rPPG model"""
        class ChrominanceModel(nn.Module):
            def __init__(self):
                super().__init__()
                self.spatial_conv = nn.Sequential(
                    nn.Conv2d(3, 16, 3, padding=1),
                    nn.ReLU(),
                    nn.Conv2d(16, 32, 3, padding=1),
                    nn.ReLU(),
                    nn.AdaptiveAvgPool2d((1, 1))
                )

                self.temporal_conv = nn.Sequential(
                    nn.Conv1d(32, 64, kernel_size=5, padding=2),
                    nn.ReLU(),
                    nn.Conv1d(64, 32, kernel_size=5, padding=2),
                    nn.ReLU(),
                    nn.AdaptiveAvgPool1d(1)
                )

                self.regressor = nn.Linear(32, 1)

            def forward(self, x):
                # x: (batch, time, channels, height, width)
                batch_size, time_steps, channels, h, w = x.shape

                # Process each frame spatially
                spatial_features = []
                for t in range(time_steps):
                    frame = x[:, t]  # (batch, channels, h, w)
                    features = self.spatial_conv(frame)
                    features = features.view(batch_size, -1)  # (batch, 32)
                    spatial_features.append(features)

                # Stack temporal features
                temporal_input = torch.stack(spatial_features, dim=1)  # (batch, time, 32)
                temporal_input = temporal_input.permute(0, 2, 1)  # (batch, 32, time)

                # Temporal convolution
                output = self.temporal_conv(temporal_input)
                output = output.view(batch_size, -1)
                output = self.regressor(output)
                return output

    def _extract_roi(self, frame: np.ndarray) -> np.ndarray:
        """Extract face ROI for rPPG analysis"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Haar cascade for face detection
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)

        if len(faces) == 0:
            # Return center region if no face detected
            h, w = frame.shape[:2]
            return frame[h//4:3*h//4, w//4:3*w//4]

        # Use the largest face
        x, y, w, h = max(faces, key=lambda f: f[2] * f[3])

        # Extract forehead region (better for rPPG)
        forehead_y = y
        forehead_h = h // 3
        forehead_roi = frame[forehead_y:forehead_y+forehead_h, x:x+w]

        return forehead_roi if forehead_roi.size > 0 else frame[y:y+h, x:x+w]

    def _extract_chrominance_signal(self, frames: list) -> np.ndarray:
        """Extract chrominance-based rPPG signal"""
        if len(frames) < 30:  # Need sufficient frames for pulse detection
            return np.zeros(len(frames))

        chrominance_signals = []

        for frame in frames:
            roi = self._extract_roi(frame)

            # Convert to YUV color space
            yuv = cv2.cvtColor(roi, cv2.COLOR_BGR2YUV)

            # Extract chrominance channels
            u_channel = yuv[:, :, 1]
            v_channel = yuv[:, :, 2]

            # Calculate mean chrominance values
            u_mean = np.mean(u_channel)
            v_mean = np.mean(v_channel)

            chrominance_signals.append([u_mean, v_mean])

        chrominance_signals = np.array(chrominance_signals)

        # Calculate chrominance signal (X_s = U - V)
        chrominance_signal = chrominance_signals[:, 0] - chrominance_signals[:, 1]

        return chrominance_signal

    def _apply_pos_method(self, frames: list) -> np.ndarray:
        """Apply Plane-Orthogonal-to-Skin (POS) method"""
        if len(frames) < 10:
            return np.zeros(len(frames))

        # Extract RGB signals from forehead ROI
        rgb_signals = []

        for frame in frames:
            roi = self._extract_roi(frame)
            rgb_mean = cv2.mean(roi)[:3]  # BGR to RGB
            rgb_signals.append([rgb_mean[2], rgb_mean[1], rgb_mean[0]])  # RGB order

        rgb_signals = np.array(rgb_signals)

        # POS algorithm
        # Project RGB signals onto skin-tone plane
        rgb_mean = np.mean(rgb_signals, axis=0)
        rgb_std = np.std(rgb_signals, axis=0)

        # POS projection
        pos_signal = (rgb_signals[:, 0] - rgb_mean[0]) / rgb_std[0] - \
                    (rgb_signals[:, 1] - rgb_mean[1]) / rgb_std[1] * 0.5 - \
                    (rgb_signals[:, 2] - rgb_mean[2]) / rgb_std[2] * 0.5

        return pos_signal

    def _calculate_pulse_bpm(self, signal: np.ndarray, fps: float = 30.0) -> float:
        """Calculate pulse rate in BPM from rPPG signal"""
        if len(signal) < 30:
            return 0.0

        try:
            # Detrend signal
            detrended = signal - np.mean(signal)

            # Bandpass filter (0.5-4 Hz for heart rate)
            nyquist = fps / 2
            low = 0.5 / nyquist
            high = 4.0 / nyquist
            b, a = signal.butter(4, [low, high], btype='band')
            filtered = signal.filtfilt(b, a, detrended)

            # FFT analysis
            fft_result = fft(filtered)
            freqs = fftfreq(len(filtered), 1/fps)

            # Find dominant frequency in heart rate range (0.5-4 Hz)
            valid_indices = (freqs > 0.5) & (freqs < 4.0)
            valid_fft = np.abs(fft_result[valid_indices])
            valid_freqs = freqs[valid_indices]

            if len(valid_fft) == 0:
                return 0.0

            # Find peak frequency
            peak_idx = np.argmax(valid_fft)
            peak_freq = valid_freqs[peak_idx]

            # Convert to BPM
            bpm = peak_freq * 60.0

            # Validate BPM range (40-180)
            return max(40.0, min(180.0, bpm))

        except Exception as e:
            logger.error(f"Pulse calculation failed: {e}")
            return 0.0

    def _calculate_snr(self, signal: np.ndarray) -> float:
        """Calculate Signal-to-Noise Ratio"""
        if len(signal) == 0:
            return 0.0

        try:
            # Detrend signal
            detrended = signal - np.mean(signal)

            # Calculate power spectral density
            freqs, psd = signal.welch(detrended, fs=30.0, nperseg=min(256, len(detrended)))

            # Find signal power in heart rate band (0.5-4 Hz)
            signal_band = (freqs >= 0.5) & (freqs <= 4.0)
            noise_band = (freqs < 0.5) | (freqs > 4.0)

            signal_power = np.sum(psd[signal_band])
            noise_power = np.sum(psd[noise_band])

            if noise_power == 0:
                return 100.0  # Very high SNR

            snr = 10 * np.log10(signal_power / noise_power)
            return max(0.0, min(50.0, snr))  # Clamp to reasonable range

        except Exception as e:
            logger.error(f"SNR calculation failed: {e}")
            return 0.0

    def _extract_frames(self, video_data: bytes) -> list:
        """Extract frames from video"""
        nparr = np.frombuffer(video_data, np.uint8)
        video = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if video is None:
            return []

        # For demo: simulate multiple frames from single image
        # In production: decode actual video frames
        return [video] * 60  # 2 seconds at 30fps

    async def analyze(self, video_data: bytes) -> float:
        """
        Analyze rPPG signal for physiological validation
        Returns: rPPG anomaly score (0.0-1.0, higher = more suspicious)
        """
        try:
            frames = self._extract_frames(video_data)

            if len(frames) < 30:
                return 0.5

            # Extract chrominance signal
            chrominance_signal = self._extract_chrominance_signal(frames)

            # Extract POS signal
            pos_signal = self._apply_pos_method(frames)

            # Calculate pulse rates
            chrominance_bpm = self._calculate_pulse_bpm(chrominance_signal)
            pos_bpm = self._calculate_pulse_bpm(pos_signal)

            # Calculate SNRs
            chrominance_snr = self._calculate_snr(chrominance_signal)
            pos_snr = self._calculate_snr(pos_signal)

            # Validate pulse consistency
            bpm_consistency = 1.0 - abs(chrominance_bpm - pos_bpm) / max(chrominance_bpm, pos_bpm, 1.0)

            # Overall rPPG score based on signal quality and consistency
            avg_snr = (chrominance_snr + pos_snr) / 2.0
            snr_score = min(avg_snr / 20.0, 1.0)  # Normalize SNR to 0-1

            # Combine factors
            rppg_score = (bpm_consistency * 0.6) + (snr_score * 0.4)

            # Convert to anomaly score (lower rPPG quality = higher anomaly)
            anomaly_score = 1.0 - rppg_score

            return float(anomaly_score)

        except Exception as e:
            logger.error(f"rPPG analysis failed: {e}")
            return 0.5
