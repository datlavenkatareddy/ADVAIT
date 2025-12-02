import torch
import torch.nn as nn
from torchvision import transforms
import cv2
import numpy as np
from PIL import Image
import logging

logger = logging.getLogger(__name__)

class SpoofDetector:
    def __init__(self, device):
        self.device = device
        self.model = None
        self._load_model()

    def _load_model(self):
        """Load spoof detection model (2D/3D analysis)"""
        try:
            # Using a ResNet-based model for spoof detection
            self.model = torch.hub.load('pytorch/vision:v0.10.0', 'resnet50', pretrained=True)

            # Modify final layer for binary classification (real/fake)
            num_features = self.model.fc.in_features
            self.model.fc = nn.Linear(num_features, 2)

            # Load trained weights (placeholder)
            # self.model.load_state_dict(torch.load("models/spoof_resnet.pth"))

            self.model = self.model.to(self.device)
            self.model.eval()

            logger.info("Spoof detector model loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load spoof model: {e}")
            self.model = self._create_fallback_model()

    def _create_fallback_model(self):
        """Create fallback spoof detection model"""
        class SpoofCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.features = nn.Sequential(
                    nn.Conv2d(3, 64, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(64, 128, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.AdaptiveAvgPool2d((7, 7))
                )
                self.classifier = nn.Sequential(
                    nn.Linear(128 * 7 * 7, 256),
                    nn.ReLU(),
                    nn.Dropout(0.5),
                    nn.Linear(256, 2)
                )

            def forward(self, x):
                x = self.features(x)
                x = x.view(x.size(0), -1)
                x = self.classifier(x)
                return x

        model = SpoofCNN().to(self.device)
        model.eval()
        return model

    def _extract_frames(self, video_data: bytes) -> list:
        """Extract frames from video"""
        # Similar to deepfake detector
        nparr = np.frombuffer(video_data, np.uint8)
        video = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if video is None or len(video.shape) == 3:
            return [video] if video is not None else []

        # Video processing (simplified)
        frames = []
        # In production: proper video decoding
        frames.append(video)  # Placeholder
        return frames

    def _preprocess_frame(self, frame: np.ndarray) -> torch.Tensor:
        """Preprocess frame for spoof detection"""
        transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

        # Convert BGR to RGB
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        tensor = transform(frame_rgb).unsqueeze(0).to(self.device)
        return tensor

    def _analyze_3d_spoof(self, frames: list) -> float:
        """Analyze 3D spoofing patterns"""
        if len(frames) < 2:
            return 0.0

        # Simple motion analysis for 3D spoof detection
        # In production: use depth estimation, face warping detection
        motion_scores = []

        for i in range(1, len(frames)):
            prev = cv2.cvtColor(frames[i-1], cv2.COLOR_BGR2GRAY)
            curr = cv2.cvtColor(frames[i], cv2.COLOR_BGR2GRAY)

            # Optical flow magnitude as spoof indicator
            flow = cv2.calcOpticalFlowFarneback(prev, curr, None, 0.5, 3, 15, 3, 5, 1.2, 0)
            mag, _ = cv2.cartToPolar(flow[..., 0], flow[..., 1])
            motion_scores.append(np.mean(mag))

        # Low motion might indicate 2D spoof (printed photo)
        avg_motion = np.mean(motion_scores)
        spoof_score = max(0, 1 - avg_motion / 10.0)  # Normalize

        return min(spoof_score, 1.0)

    async def analyze(self, video_data: bytes) -> float:
        """
        Analyze video for spoofing attacks (2D/3D)
        Returns: spoof probability (0.0-1.0, higher = more likely spoof)
        """
        try:
            frames = self._extract_frames(video_data)

            if not frames:
                return 0.5

            # 2D Spoof detection
            spoof_scores = []
            with torch.no_grad():
                for frame in frames[:5]:  # Limit frames
                    tensor = self._preprocess_frame(frame)
                    outputs = self.model(tensor)
                    probs = torch.softmax(outputs, dim=1)
                    spoof_prob = probs[0][1].item()  # Assuming label 1 is spoof
                    spoof_scores.append(spoof_prob)

            spoof_2d = np.mean(spoof_scores)

            # 3D Spoof detection
            spoof_3d = self._analyze_3d_spoof(frames)

            # Combine 2D and 3D scores
            combined_score = (spoof_2d * 0.7) + (spoof_3d * 0.3)

            return float(combined_score)

        except Exception as e:
            logger.error(f"Spoof analysis failed: {e}")
            return 0.5
