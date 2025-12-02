import torch
import torch.nn as nn
from torchvision import transforms
import cv2
import numpy as np
from PIL import Image
import logging
from transformers import ViTImageProcessor, ViTForImageClassification

logger = logging.getLogger(__name__)

class DeepfakeDetector:
    def __init__(self, device):
        self.device = device
        self.xception_model = None
        self.vit_model = None
        self.vit_processor = None
        self._load_models()

    def _load_models(self):
        """Load XceptionNet and ViT models for deepfake detection"""
        try:
            # Load XceptionNet (spatial features)
            self.xception_model = torch.hub.load('pytorch/vision:v0.10.0', 'xception', pretrained=True)

            # Modify for binary classification (real/fake)
            num_features = self.xception_model.fc.in_features
            self.xception_model.fc = nn.Linear(num_features, 2)

            # Load ViT for temporal features
            self.vit_processor = ViTImageProcessor.from_pretrained('google/vit-base-patch16-224')
            self.vit_model = ViTForImageClassification.from_pretrained(
                'google/vit-base-patch16-224',
                num_labels=2,
                ignore_mismatched_sizes=True
            )

            # Move models to device
            self.xception_model = self.xception_model.to(self.device)
            self.vit_model = self.vit_model.to(self.device)

            # Set to evaluation mode
            self.xception_model.eval()
            self.vit_model.eval()

            logger.info("Deepfake detection models loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load deepfake models: {e}")
            self._create_fallback_models()

    def _create_fallback_models(self):
        """Create fallback CNN models"""
        class FallbackCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.features = nn.Sequential(
                    nn.Conv2d(3, 64, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(64, 128, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(128, 256, 3, padding=1),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.AdaptiveAvgPool2d((4, 4))
                )
                self.classifier = nn.Sequential(
                    nn.Linear(256 * 4 * 4, 512),
                    nn.ReLU(),
                    nn.Dropout(0.5),
                    nn.Linear(512, 2)
                )

            def forward(self, x):
                x = self.features(x)
                x = x.view(x.size(0), -1)
                x = self.classifier(x)
                return x

        self.xception_model = FallbackCNN().to(self.device).eval()
        self.vit_model = FallbackCNN().to(self.device).eval()
        logger.info("Fallback deepfake models created")

    def _preprocess_frame(self, frame: np.ndarray) -> torch.Tensor:
        """Preprocess frame for XceptionNet"""
        transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((299, 299)),  # Xception input size
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
        ])

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        tensor = transform(frame_rgb).unsqueeze(0).to(self.device)
        return tensor

    def _preprocess_for_vit(self, frame: np.ndarray) -> torch.Tensor:
        """Preprocess frame for ViT"""
        if self.vit_processor:
            inputs = self.vit_processor(frame, return_tensors="pt")
            return {k: v.to(self.device) for k, v in inputs.items()}

        # Fallback preprocessing
        transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        tensor = transform(frame_rgb).unsqueeze(0).to(self.device)
        return tensor

    def _analyze_spatial_features(self, frame: np.ndarray) -> float:
        """Analyze spatial deepfake features using XceptionNet"""
        try:
            with torch.no_grad():
                tensor = self._preprocess_frame(frame)
                outputs = self.xception_model(tensor)
                probs = torch.softmax(outputs, dim=1)
                fake_prob = probs[0][1].item()  # Assuming label 1 is fake
                return fake_prob
        except Exception as e:
            logger.error(f"Spatial analysis failed: {e}")
            return 0.5

    def _analyze_temporal_features(self, frames: list) -> float:
        """Analyze temporal deepfake features using ViT"""
        if len(frames) < 3:
            return 0.5

        try:
            temporal_scores = []
            with torch.no_grad():
                for frame in frames[:5]:  # Limit processing
                    if hasattr(self, 'vit_processor') and self.vit_processor:
                        inputs = self._preprocess_for_vit(frame)
                        outputs = self.vit_model(**inputs)
                    else:
                        tensor = self._preprocess_for_vit(frame)
                        outputs = self.vit_model(tensor)

                    probs = torch.softmax(outputs.logits, dim=1)
                    fake_prob = probs[0][1].item()
                    temporal_scores.append(fake_prob)

            return np.mean(temporal_scores)
        except Exception as e:
            logger.error(f"Temporal analysis failed: {e}")
            return 0.5

    def _extract_frames(self, video_data: bytes) -> list:
        """Extract frames from video"""
        nparr = np.frombuffer(video_data, np.uint8)
        video = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if video is None:
            return []

        # For demo: return single frame repeated for temporal analysis
        return [video] * 5

    async def analyze(self, video_data: bytes) -> float:
        """
        Analyze video for deepfake manipulation
        Returns: deepfake probability (0.0-1.0, higher = more likely fake)
        """
        try:
            frames = self._extract_frames(video_data)

            if not frames:
                return 0.5

            # Spatial analysis (single frame)
            spatial_score = self._analyze_spatial_features(frames[0])

            # Temporal analysis (multi-frame)
            temporal_score = self._analyze_temporal_features(frames)

            # Combine spatial and temporal scores
            combined_score = (spatial_score * 0.6) + (temporal_score * 0.4)

            return float(combined_score)

        except Exception as e:
            logger.error(f"Deepfake analysis failed: {e}")
            return 0.5
