import torch
import torch.nn as nn
from torchvision import transforms
import cv2
import numpy as np
from PIL import Image
import logging
import math

logger = logging.getLogger(__name__)

class GazeEngine:
    def __init__(self, device):
        self.device = device
        self.gaze_model = None
        self._load_model()

    def _load_model(self):
        """Load gaze estimation model"""
        try:
            # Using a simple CNN for gaze estimation
            self.gaze_model = self._create_gaze_model()
            self.gaze_model = self.gaze_model.to(self.device)
            self.gaze_model.eval()

            logger.info("Gaze estimation model loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load gaze model: {e}")

    def _create_gaze_model(self) -> nn.Module:
        """Create gaze estimation CNN"""
        class GazeCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.features = nn.Sequential(
                    nn.Conv2d(3, 32, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(32, 64, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(64, 128, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.AdaptiveAvgPool2d((4, 4))
                )

                self.regressor = nn.Sequential(
                    nn.Linear(128 * 4 * 4, 256),
                    nn.ReLU(),
                    nn.Dropout(0.5),
                    nn.Linear(256, 2)  # yaw, pitch
                )

            def forward(self, x):
                x = self.features(x)
                x = x.view(x.size(0), -1)
                x = self.regressor(x)
                return x

        return GazeCNN()

    def _extract_eye_roi(self, frame: np.ndarray) -> tuple:
        """Extract eye regions from face"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Haar cascades for eye detection
        eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_eye.xml')
        eyes = eye_cascade.detectMultiScale(gray, 1.1, 4)

        eye_rois = []
        for (x, y, w, h) in eyes[:2]:  # Max 2 eyes
            eye_roi = frame[y:y+h, x:x+w]
            eye_roi = cv2.resize(eye_roi, (64, 32))
            eye_rois.append(eye_roi)

        return eye_rois

    def _preprocess_eye(self, eye_roi: np.ndarray) -> torch.Tensor:
        """Preprocess eye region for gaze estimation"""
        transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

        eye_rgb = cv2.cvtColor(eye_roi, cv2.COLOR_BGR2RGB)
        tensor = transform(eye_rgb).unsqueeze(0).to(self.device)
        return tensor

    def _estimate_gaze(self, eye_rois: list) -> tuple:
        """Estimate gaze direction from eye regions"""
        if not eye_rois:
            return 0.0, 0.0  # Neutral gaze

        try:
            gaze_angles = []

            with torch.no_grad():
                for eye_roi in eye_rois:
                    tensor = self._preprocess_eye(eye_roi)
                    angles = self.gaze_model(tensor)
                    gaze_angles.append(angles.squeeze().cpu().numpy())

            # Average gaze from both eyes
            avg_angles = np.mean(gaze_angles, axis=0)
            yaw, pitch = avg_angles

            return float(yaw), float(pitch)

        except Exception as e:
            logger.error(f"Gaze estimation failed: {e}")
            return 0.0, 0.0

    def _detect_distraction(self, gaze_sequence: list) -> float:
        """Detect distracted behavior from gaze patterns"""
        if len(gaze_sequence) < 5:
            return 0.0

        # Analyze gaze stability and focus
        yaw_angles = [gaze[0] for gaze in gaze_sequence]
        pitch_angles = [gaze[1] for gaze in gaze_sequence]

        # Calculate gaze variance (higher variance = more distracted)
        yaw_variance = np.var(yaw_angles)
        pitch_variance = np.var(pitch_angles)

        # Normalize variance to distraction score
        max_expected_variance = 0.5  # Radians
        distraction_score = min((yaw_variance + pitch_variance) / max_expected_variance, 1.0)

        return distraction_score

    def _analyze_attention(self, gaze_angles: tuple) -> float:
        """Analyze attention level from gaze direction"""
        yaw, pitch = gaze_angles

        # Ideal attention zone (looking at camera/screen)
        ideal_yaw = 0.0
        ideal_pitch = 0.0

        # Calculate angular distance from ideal
        angle_distance = math.sqrt(yaw**2 + pitch**2)

        # Convert to attention score (closer to ideal = higher attention)
        attention_score = max(0.0, 1.0 - angle_distance / math.pi)

        return attention_score

    def _extract_frames(self, video_data: bytes) -> list:
        """Extract frames from video"""
        nparr = np.frombuffer(video_data, np.uint8)
        video = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if video is None:
            return []

        # For demo: return single frame repeated
        return [video] * 10  # Simulate temporal sequence

    async def analyze(self, video_data: bytes) -> float:
        """
        Analyze gaze and distracted behavior
        Returns: distraction score (0.0-1.0, higher = more distracted)
        """
        try:
            frames = self._extract_frames(video_data)

            if len(frames) < 3:
                return 0.5

            # Analyze gaze in temporal sequence
            gaze_sequence = []

            for frame in frames[:10]:  # Limit processing
                eye_rois = self._extract_eye_roi(frame)
                gaze_angles = self._estimate_gaze(eye_rois)
                gaze_sequence.append(gaze_angles)

            # Detect distraction patterns
            distraction_score = self._detect_distraction(gaze_sequence)

            # Analyze current attention
            current_gaze = gaze_sequence[-1] if gaze_sequence else (0.0, 0.0)
            attention_score = self._analyze_attention(current_gaze)

            # Combine distraction and attention
            # Higher distraction + lower attention = higher final score
            final_score = (distraction_score * 0.7) + ((1 - attention_score) * 0.3)

            return final_score

        except Exception as e:
            logger.error(f"Gaze analysis failed: {e}")
            return 0.5
