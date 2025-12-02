import torch
import torch.nn as nn
from torchvision import transforms
import cv2
import numpy as np
import logging
from typing import Tuple, Optional

logger = logging.getLogger(__name__)

class RoomGuardian:
    def __init__(self, device):
        self.device = device
        self.yolo_model = None
        self.audio_anomaly_model = None
        self.optical_flow_model = None
        self._load_models()

    def _load_models(self):
        """Load YOLO, audio anomaly, and optical flow models"""
        try:
            # Load YOLOv8 for person detection (simplified as ResNet)
            self.yolo_model = torch.hub.load('pytorch/vision:v0.10.0', 'resnet50', pretrained=True)

            # Modify for person detection
            num_features = self.yolo_model.fc.in_features
            self.yolo_model.fc = nn.Linear(num_features, 2)  # person/no-person

            # Audio anomaly detection model
            self.audio_anomaly_model = self._create_audio_anomaly_model()

            # Optical flow model (simplified)
            self.optical_flow_model = self._create_optical_flow_model()

            # Move to device
            self.yolo_model = self.yolo_model.to(self.device)
            self.audio_anomaly_model = self.audio_anomaly_model.to(self.device)
            self.optical_flow_model = self.optical_flow_model.to(self.device)

            self.yolo_model.eval()
            self.audio_anomaly_model.eval()
            self.optical_flow_model.eval()

            logger.info("Room guardian models loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load room guardian models: {e}")

    def _create_audio_anomaly_model(self) -> nn.Module:
        """Create audio anomaly detection model"""
        class AudioAnomalyCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.features = nn.Sequential(
                    nn.Conv2d(1, 32, kernel_size=(3, 3), padding=(1, 1)),
                    nn.ReLU(),
                    nn.MaxPool2d(kernel_size=(2, 2)),
                    nn.Conv2d(32, 64, kernel_size=(3, 3), padding=(1, 1)),
                    nn.ReLU(),
                    nn.MaxPool2d(kernel_size=(2, 2)),
                    nn.Conv2d(64, 128, kernel_size=(3, 3), padding=(1, 1)),
                    nn.ReLU(),
                    nn.AdaptiveAvgPool2d((4, 4))
                )

                self.classifier = nn.Sequential(
                    nn.Linear(128 * 4 * 4, 256),
                    nn.ReLU(),
                    nn.Dropout(0.5),
                    nn.Linear(256, 2)  # normal/anomalous
                )

            def forward(self, x):
                x = self.features(x)
                x = x.view(x.size(0), -1)
                x = self.classifier(x)
                return x

        return AudioAnomalyCNN()

    def _create_optical_flow_model(self) -> nn.Module:
        """Create optical flow analysis model"""
        class OpticalFlowCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.features = nn.Sequential(
                    nn.Conv2d(2, 32, kernel_size=3, padding=1),  # 2 channels for flow (dx, dy)
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(32, 64, kernel_size=3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.AdaptiveAvgPool2d((4, 4))
                )

                self.classifier = nn.Sequential(
                    nn.Linear(64 * 4 * 4, 128),
                    nn.ReLU(),
                    nn.Dropout(0.5),
                    nn.Linear(128, 2)  # normal/suspicious movement
                )

            def forward(self, x):
                x = self.features(x)
                x = x.view(x.size(0), -1)
                x = self.classifier(x)
                return x

        return OpticalFlowCNN()

    def _detect_persons(self, frame: np.ndarray) -> int:
        """Detect number of persons in frame using YOLO-like model"""
        try:
            # Preprocess frame
            transform = transforms.Compose([
                transforms.ToPILImage(),
                transforms.Resize((224, 224)),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
            ])

            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            tensor = transform(frame_rgb).unsqueeze(0).to(self.device)

            with torch.no_grad():
                outputs = self.yolo_model(tensor)
                probs = torch.softmax(outputs, dim=1)
                person_prob = probs[0][1].item()

            # Estimate person count based on confidence
            # This is simplified; real YOLO would give bounding boxes
            person_count = int(person_prob * 3)  # Max 3 persons for demo

            return person_count

        except Exception as e:
            logger.error(f"Person detection failed: {e}")
            return 0

    def _analyze_optical_flow(self, frames: list) -> float:
        """Analyze optical flow for suspicious movements"""
        if len(frames) < 2:
            return 0.0

        try:
            flow_magnitudes = []

            for i in range(1, len(frames)):
                prev = cv2.cvtColor(frames[i-1], cv2.COLOR_BGR2GRAY)
                curr = cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY)

                # Calculate optical flow
                flow = cv2.calcOpticalFlowFarneback(prev, curr, None, 0.5, 3, 15, 3, 5, 1.2, 0)

                # Calculate flow magnitude
                mag, _ = cv2.cartToPolar(flow[..., 0], flow[..., 1])
                avg_magnitude = np.mean(mag)
                flow_magnitudes.append(avg_magnitude)

            # Analyze flow patterns
            avg_flow = np.mean(flow_magnitudes)
            flow_variance = np.var(flow_magnitudes)

            # High variance might indicate suspicious activity
            # Normalize to 0-1 anomaly score
            anomaly_score = min(flow_variance / 100.0, 1.0)

            return anomaly_score

        except Exception as e:
            logger.error(f"Optical flow analysis failed: {e}")
            return 0.0

    def _analyze_audio_anomaly(self, audio_data: Optional[bytes]) -> float:
        """Analyze audio for anomalies (whispers, background noise)"""
        if audio_data is None:
            return 0.0

        try:
            # Convert audio bytes to spectrogram-like representation
            # This is simplified; real implementation would use librosa
            audio_array = np.frombuffer(audio_data, dtype=np.float32)

            if len(audio_array) == 0:
                return 0.0

            # Create simple spectrogram approximation
            window_size = min(1024, len(audio_array))
            spectrogram = []

            for i in range(0, len(audio_array) - window_size, window_size // 2):
                window = audio_array[i:i + window_size]
                fft_result = np.abs(np.fft.fft(window))
                spectrogram.append(fft_result[:256])  # First 256 frequency bins

            if not spectrogram:
                return 0.0

            spectrogram = np.array(spectrogram)
            spectrogram = cv2.resize(spectrogram, (64, 64))

            # Normalize
            spectrogram = (spectrogram - np.min(spectrogram)) / (np.max(spectrogram) - np.min(spectrogram) + 1e-8)

            # Convert to tensor
            tensor = torch.FloatTensor(spectrogram).unsqueeze(0).unsqueeze(0).to(self.device)

            with torch.no_grad():
                outputs = self.audio_anomaly_model(tensor)
                probs = torch.softmax(outputs, dim=1)
                anomaly_prob = probs[0][1].item()

            return anomaly_prob

        except Exception as e:
            logger.error(f"Audio anomaly analysis failed: {e}")
            return 0.0

    def _analyze_environment(self, frame: np.ndarray) -> float:
        """Analyze environment for tampering or inconsistencies"""
        try:
            # Simple environment analysis
            # Check for unusual lighting, shadows, or objects

            # Convert to HSV for lighting analysis
            hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

            # Analyze brightness distribution
            brightness = hsv[:, :, 2]
            brightness_std = np.std(brightness)

            # Analyze color distribution
            color_std = np.std(frame.reshape(-1, 3), axis=0).mean()

            # Combine metrics (higher values might indicate tampering)
            env_score = (brightness_std + color_std) / 200.0
            env_score = min(env_score, 1.0)

            return env_score

        except Exception as e:
            logger.error(f"Environment analysis failed: {e}")
            return 0.0

    def _extract_frames(self, video_data: bytes) -> list:
        """Extract frames from video"""
        nparr = np.frombuffer(video_data, np.uint8)
        video = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if video is None:
            return []

        # For demo: return multiple frames
        return [video] * 10

    async def analyze(self, video_data: bytes) -> Tuple[float, float]:
        """
        Analyze room environment for security threats
        Returns: (multi_person_score, audio_anomaly_score)
        """
        try:
            frames = self._extract_frames(video_data)

            if not frames:
                return 0.0, 0.0

            # Multi-person detection
            person_counts = [self._detect_persons(frame) for frame in frames[:3]]
            avg_person_count = np.mean(person_counts)

            # Multiple persons = higher anomaly score
            multi_person_score = min(avg_person_count / 2.0, 1.0)  # Max 2 persons expected

            # Optical flow analysis for movement anomalies
            optical_flow_score = self._analyze_optical_flow(frames)

            # Environment analysis
            env_scores = [self._analyze_environment(frame) for frame in frames[:3]]
            avg_env_score = np.mean(env_scores)

            # Audio anomaly (placeholder - would need audio data)
            audio_anomaly_score = 0.0  # No audio data in current implementation

            # Combine scores for final multi-person score
            combined_multi_person = (multi_person_score * 0.5) + (optical_flow_score * 0.3) + (avg_env_score * 0.2)

            return float(combined_multi_person), float(audio_anomaly_score)

        except Exception as e:
            logger.error(f"Room guardian analysis failed: {e}")
            return 0.0, 0.0
