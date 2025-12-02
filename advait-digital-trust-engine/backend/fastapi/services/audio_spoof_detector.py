import torch
import torch.nn as nn
import numpy as np
import librosa
import cv2
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class AudioSpoofDetector:
    def __init__(self, device):
        self.device = device
        self.model = None
        self._load_model()

    def _load_model(self):
        """Load audio spoof detection model"""
        try:
            # Create audio spoof detection model
            self.model = self._create_audio_spoof_model()
            self.model = self.model.to(self.device)
            self.model.eval()

            logger.info("Audio spoof detector model loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load audio spoof model: {e}")
            self.model = self._create_fallback_model()

    def _create_audio_spoof_model(self) -> nn.Module:
        """Create audio spoof detection model"""
        class AudioSpoofCNN(nn.Module):
            def __init__(self):
                super().__init__()
                # Feature extraction for audio
                self.features = nn.Sequential(
                    nn.Conv2d(1, 32, kernel_size=(3, 3), padding=(1, 1)),
                    nn.ReLU(),
                    nn.MaxPool2d(kernel_size=(2, 2)),
                    nn.Conv2d(32, 64, kernel_size=(3, 3), padding=(1, 1)),
                    nn.ReLU(),
                    nn.MaxPool2d(kernel_size=(2, 2)),
                    nn.Conv2d(64, 128, kernel_size=(3, 3), padding=(1, 1)),
                    nn.ReLU(),
                    nn.MaxPool2d(kernel_size=(2, 2)),
                    nn.Conv2d(128, 256, kernel_size=(3, 3), padding=(1, 1)),
                    nn.ReLU(),
                    nn.AdaptiveAvgPool2d((4, 4))
                )

                # Classifier for real/fake audio
                self.classifier = nn.Sequential(
                    nn.Linear(256 * 4 * 4, 512),
                    nn.ReLU(),
                    nn.Dropout(0.5),
                    nn.Linear(512, 256),
                    nn.ReLU(),
                    nn.Dropout(0.5),
                    nn.Linear(256, 2)  # real/fake
                )

            def forward(self, x):
                x = self.features(x)
                x = x.view(x.size(0), -1)
                x = self.classifier(x)
                return x

        return AudioSpoofCNN()

    def _create_fallback_model(self) -> nn.Module:
        """Create fallback audio spoof detection model"""
        class FallbackAudioSpoof(nn.Module):
            def __init__(self):
                super().__init__()
                self.classifier = nn.Sequential(
                    nn.Linear(128, 64),
                    nn.ReLU(),
                    nn.Linear(64, 2)
                )

            def forward(self, x):
                # Flatten if needed
                if x.dim() > 2:
                    x = x.view(x.size(0), -1)
                # Pad or truncate to 128 features
                if x.size(1) < 128:
                    padding = torch.zeros(x.size(0), 128 - x.size(1)).to(x.device)
                    x = torch.cat([x, padding], dim=1)
                elif x.size(1) > 128:
                    x = x[:, :128]
                return self.classifier(x)

        return FallbackAudioSpoof()

    def _extract_features(self, audio_data: bytes) -> Optional[torch.Tensor]:
        """Extract features from audio data"""
        try:
            # Convert bytes to numpy array
            audio_array = np.frombuffer(audio_data, dtype=np.float32)

            if len(audio_array) == 0:
                return None

            # Resample to standard sample rate if needed
            sample_rate = 16000
            if len(audio_array) > 1:
                # Normalize audio
                audio_array = audio_array / (np.max(np.abs(audio_array)) + 1e-8)

            # Compute mel-spectrogram
            try:
                if len(audio_array) > 100:  # Minimum length check
                    mel_spec = librosa.feature.melspectrogram(
                        y=audio_array,
                        sr=sample_rate,
                        n_mels=64,
                        fmax=8000
                    )
                    mel_spec_db = librosa.power_to_db(mel_spec, ref=np.max)
                else:
                    # Create dummy spectrogram for very short audio
                    mel_spec_db = np.zeros((64, 128))
            except Exception:
                # Fallback: create simple spectrogram
                window_size = min(1024, len(audio_array))
                if window_size < 100:
                    return None
                
                # Simple FFT-based spectrogram
                fft_result = np.abs(np.fft.fft(audio_array[:window_size]))
                # Reshape to match mel-spectrogram dimensions
                mel_spec_db = np.tile(fft_result[:64, np.newaxis], (1, 128))

            # Normalize
            mel_spec_db = (mel_spec_db - np.min(mel_spec_db)) / (np.max(mel_spec_db) - np.min(mel_spec_db) + 1e-8)

            # Resize to standard dimensions
            mel_spec_db = cv2.resize(mel_spec_db, (128, 64))

            # Convert to tensor
            tensor = torch.FloatTensor(mel_spec_db).unsqueeze(0).unsqueeze(0).to(self.device)

            return tensor

        except Exception as e:
            logger.error(f"Feature extraction failed: {e}")
            return None

    def _detect_replay_attack(self, audio_array: np.ndarray) -> float:
        """Detect replay attack patterns"""
        try:
            # Analyze spectral characteristics for replay attacks
            # Replayed audio often has different frequency characteristics

            # Compute spectral centroid
            spectral_centroids = librosa.feature.spectral_centroid(y=audio_array)[0]
            centroid_std = np.std(spectral_centroids)

            # Compute zero crossing rate
            zcr = librosa.feature.zero_crossing_rate(audio_array)[0]
            zcr_std = np.std(zcr)

            # High variance in these features might indicate replay
            replay_score = min((centroid_std + zcr_std) / 100.0, 1.0)

            return replay_score

        except Exception as e:
            logger.error(f"Replay attack detection failed: {e}")
            return 0.5

    def _detect_synthetic_audio(self, audio_array: np.ndarray) -> float:
        """Detect synthetic/generated audio"""
        try:
            # Analyze for synthetic audio characteristics
            # Synthetic audio often has artifacts in higher frequencies

            # Compute spectral rolloff
            rolloff = librosa.feature.spectral_rolloff(y=audio_array)[0]
            rolloff_mean = np.mean(rolloff)

            # Check for unusual frequency patterns
            # Synthetic audio might have cleaner frequency patterns
            spectral_flatness = librosa.feature.spectral_flatness(y=audio_array)[0]
            flatness_mean = np.mean(spectral_flatness)

            # Combine indicators
            synthetic_score = min((1.0 - flatness_mean) * rolloff_mean / 10000.0, 1.0)

            return synthetic_score

        except Exception as e:
            logger.error(f"Synthetic audio detection failed: {e}")
            return 0.5

    async def analyze(self, audio_data: Optional[bytes]) -> float:
        """
        Analyze audio for spoofing attacks
        Returns: spoof probability (0.0-1.0, higher = more likely spoof)
        """
        if audio_data is None:
            return 0.0

        try:
            # Extract features
            features = self._extract_features(audio_data)

            if features is None:
                return 0.5

            # Model-based detection
            spoof_scores = []
            with torch.no_grad():
                outputs = self.model(features)
                probs = torch.softmax(outputs, dim=1)
                spoof_prob = probs[0][1].item()  # Assuming label 1 is spoof
                spoof_scores.append(spoof_prob)

            model_score = np.mean(spoof_scores) if spoof_scores else 0.5

            # Convert audio bytes to numpy for heuristic analysis
            try:
                audio_array = np.frombuffer(audio_data, dtype=np.float32)
                if len(audio_array) > 0:
                    # Normalize
                    audio_array = audio_array / (np.max(np.abs(audio_array)) + 1e-8)

                    # Heuristic-based detection
                    replay_score = self._detect_replay_attack(audio_array)
                    synthetic_score = self._detect_synthetic_audio(audio_array)

                    # Combine model and heuristic scores
                    combined_score = (
                        model_score * 0.6 +
                        replay_score * 0.2 +
                        synthetic_score * 0.2
                    )
                else:
                    combined_score = model_score
            except Exception as e:
                logger.warning(f"Heuristic analysis failed, using model score only: {e}")
                combined_score = model_score

            return float(combined_score)

        except Exception as e:
            logger.error(f"Audio spoof analysis failed: {e}")
            return 0.5

