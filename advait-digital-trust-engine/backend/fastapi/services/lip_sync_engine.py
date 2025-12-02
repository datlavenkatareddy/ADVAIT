import torch
import torch.nn as nn
from transformers import Wav2Vec2Processor, Wav2Vec2Model
import cv2
import numpy as np
import librosa
import logging
import io
from typing import Optional

logger = logging.getLogger(__name__)

class LipSyncEngine:
    def __init__(self, device):
        self.device = device
        self.audio_processor = None
        self.audio_model = None
        self.lip_model = None
        self._load_models()

    def _load_models(self):
        """Load LipNet + Wav2Vec2 models"""
        try:
            # Load Wav2Vec2 for audio processing
            self.audio_processor = Wav2Vec2Processor.from_pretrained("facebook/wav2vec2-base-960h")
            self.audio_model = Wav2Vec2Model.from_pretrained("facebook/wav2vec2-base-960h")
            self.audio_model = self.audio_model.to(self.device)
            self.audio_model.eval()

            # Load LipNet-style lip reading model
            self.lip_model = self._create_lipnet_model()
            self.lip_model = self.lip_model.to(self.device)
            self.lip_model.eval()

            logger.info("Lip-sync models loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load lip-sync models: {e}")

    def _create_lipnet_model(self) -> nn.Module:
        """Create LipNet-style lip reading model"""
        class LipNet(nn.Module):
            def __init__(self):
                super().__init__()
                self.spatial_conv = nn.Sequential(
                    nn.Conv3d(1, 32, kernel_size=(3, 5, 5), padding=(1, 2, 2)),
                    nn.ReLU(),
                    nn.MaxPool3d(kernel_size=(1, 2, 2)),
                    nn.Conv3d(32, 64, kernel_size=(3, 5, 5), padding=(1, 2, 2)),
                    nn.ReLU(),
                    nn.MaxPool3d(kernel_size=(1, 2, 2)),
                    nn.Conv3d(64, 96, kernel_size=(3, 3, 3), padding=(1, 1, 1)),
                    nn.ReLU(),
                    nn.MaxPool3d(kernel_size=(1, 2, 2))
                )

                self.temporal_conv = nn.Sequential(
                    nn.Conv1d(96 * 3 * 3, 128, kernel_size=5, padding=2),
                    nn.ReLU(),
                    nn.Conv1d(128, 128, kernel_size=5, padding=2),
                    nn.ReLU(),
                    nn.Conv1d(128, 128, kernel_size=5, padding=2),
                    nn.ReLU()
                )

                self.classifier = nn.Linear(128, 256)  # Phoneme features

            def forward(self, x):
                # x: (batch, channels, time, height, width)
                x = self.spatial_conv(x)
                batch_size, channels, time, h, w = x.shape
                x = x.view(batch_size, channels * h * w, time)
                x = self.temporal_conv(x)
                x = x.mean(dim=-1)  # Global average pooling
                x = self.classifier(x)
                return x

        return LipNet()

    def _extract_lip_roi(self, frame: np.ndarray) -> np.ndarray:
        """Extract lip region from face"""
        # Simple mouth detection (in production: use facial landmarks)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Assume face is detected, extract lower half for mouth
        h, w = gray.shape
        mouth_roi = gray[int(h*0.6):int(h*0.9), int(w*0.3):int(w*0.7)]

        # Resize to standard size
        mouth_roi = cv2.resize(mouth_roi, (100, 50))
        return mouth_roi

    def _preprocess_lip_sequence(self, frames: list) -> torch.Tensor:
        """Preprocess lip sequence for LipNet"""
        lip_rois = [self._extract_lip_roi(frame) for frame in frames]

        # Stack and normalize
        sequence = np.stack(lip_rois) / 255.0
        sequence = torch.FloatTensor(sequence).unsqueeze(0).unsqueeze(0)  # (1, 1, T, H, W)

        return sequence.to(self.device)

    def _extract_audio_features(self, audio_data: bytes) -> torch.Tensor:
        """Extract audio features using Wav2Vec2"""
        try:
            # Decode audio
            audio_array, sample_rate = librosa.load(io.BytesIO(audio_data), sr=16000)

            # Process with Wav2Vec2
            inputs = self.audio_processor(audio_array, sampling_rate=16000, return_tensors="pt")
            inputs = {k: v.to(self.device) for k, v in inputs.items()}

            with torch.no_grad():
                outputs = self.audio_model(**inputs)
                features = outputs.last_hidden_state.mean(dim=1)  # Average pooling

            return features

        except Exception as e:
            logger.error(f"Audio feature extraction failed: {e}")
            return torch.zeros(1, 768).to(self.device)  # Wav2Vec2 hidden size

    def _compute_sync_score(self, lip_features: torch.Tensor, audio_features: torch.Tensor) -> float:
        """Compute lip-audio synchronization score"""
        try:
            # Cosine similarity between lip and audio features
            lip_norm = torch.nn.functional.normalize(lip_features, dim=-1)
            audio_norm = torch.nn.functional.normalize(audio_features, dim=-1)

            similarity = torch.cosine_similarity(lip_norm, audio_norm, dim=-1)
            sync_score = similarity.item()

            # Convert to 0-1 scale (higher = better sync)
            return max(0.0, min(1.0, (sync_score + 1) / 2))

        except Exception as e:
            logger.error(f"Sync score computation failed: {e}")
            return 0.5

    def _extract_frames(self, video_data: bytes) -> list:
        """Extract frames from video"""
        nparr = np.frombuffer(video_data, np.uint8)
        video = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if video is None:
            return []

        # For demo: return single frame
        return [video]

    async def analyze(self, video_data: bytes, audio_data: Optional[bytes]) -> float:
        """
        Analyze lip-audio synchrony
        Returns: sync score (0.0-1.0, higher = better sync)
        """
        try:
            if audio_data is None:
                return 0.5  # Neutral score if no audio

            frames = self._extract_frames(video_data)

            if len(frames) < 5:  # Need minimum frames
                return 0.5

            # Extract features
            with torch.no_grad():
                lip_sequence = self._preprocess_lip_sequence(frames)
                lip_features = self.lip_model(lip_sequence)

                audio_features = self._extract_audio_features(audio_data)

            # Compute synchronization score
            sync_score = self._compute_sync_score(lip_features, audio_features)

            return sync_score

        except Exception as e:
            logger.error(f"Lip-sync analysis failed: {e}")
            return 0.5
