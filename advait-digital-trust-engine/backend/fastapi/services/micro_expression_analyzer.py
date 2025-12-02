import torch
import torch.nn as nn
from torchvision import transforms
import cv2
import numpy as np
import logging

logger = logging.getLogger(__name__)

class MicroExpressionAnalyzer:
    def __init__(self, device):
        self.device = device
        self.cnn_model = None
        self.lstm_model = None
        self.classifier = None
        self._load_models()

    def _load_models(self):
        """Load CNN and LSTM models for micro-expression analysis"""
        try:
            # CNN backbone for spatial feature extraction
            self.cnn_model = self._create_cnn_backbone()

            # LSTM for temporal analysis
            self.lstm_model = self._create_lstm_temporal()

            # Emotion classifier
            self.classifier = self._create_emotion_classifier()

            # Move to device
            self.cnn_model = self.cnn_model.to(self.device)
            self.lstm_model = self.lstm_model.to(self.device)
            self.classifier = self.classifier.to(self.device)

            self.cnn_model.eval()
            self.lstm_model.eval()
            self.classifier.eval()

            logger.info("Micro-expression models loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load micro-expression models: {e}")
            self._create_fallback_models()

    def _create_cnn_backbone(self) -> nn.Module:
        """Create CNN backbone for facial feature extraction"""
        class FacialCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.features = nn.Sequential(
                    nn.Conv2d(3, 64, kernel_size=3, padding=1),
                    nn.BatchNorm2d(64),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(64, 128, kernel_size=3, padding=1),
                    nn.BatchNorm2d(128),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(128, 256, kernel_size=3, padding=1),
                    nn.BatchNorm2d(256),
                    nn.ReLU(),
                    nn.MaxPool2d(2),
                    nn.Conv2d(256, 512, kernel_size=3, padding=1),
                    nn.BatchNorm2d(512),
                    nn.ReLU(),
                    nn.AdaptiveAvgPool2d((4, 4))
                )

            def forward(self, x):
                return self.features(x)

        return FacialCNN()

    def _create_lstm_temporal(self) -> nn.Module:
        """Create LSTM for temporal micro-expression analysis"""
        class TemporalLSTM(nn.Module):
            def __init__(self, input_size=512*4*4, hidden_size=256, num_layers=2):
                super().__init__()
                self.lstm = nn.LSTM(
                    input_size=input_size,
                    hidden_size=hidden_size,
                    num_layers=num_layers,
                    batch_first=True,
                    bidirectional=True,
                    dropout=0.3
                )
                self.dropout = nn.Dropout(0.5)

            def forward(self, x):
                # x: (batch, seq_len, features)
                output, (h_n, c_n) = self.lstm(x)
                # Use final hidden state from both directions
                final_hidden = torch.cat([h_n[-2], h_n[-1]], dim=1)  # (batch, hidden_size * 2)
                return self.dropout(final_hidden)

        return TemporalLSTM()

    def _create_emotion_classifier(self) -> nn.Module:
        """Create emotion classifier for 7 universal emotions"""
        class EmotionClassifier(nn.Module):
            def __init__(self, input_size=512):  # hidden_size * 2 for bidirectional
                super().__init__()
                self.classifier = nn.Sequential(
                    nn.Linear(input_size, 256),
                    nn.ReLU(),
                    nn.Dropout(0.5),
                    nn.Linear(256, 128),
                    nn.ReLU(),
                    nn.Dropout(0.3),
                    nn.Linear(128, 7)  # 7 universal emotions
                )

            def forward(self, x):
                return self.classifier(x)

        return EmotionClassifier()

    def _create_fallback_models(self):
        """Create simplified fallback models"""
        class FallbackCNN(nn.Module):
            def __init__(self):
                super().__init__()
                self.features = nn.Sequential(
                    nn.Conv2d(3, 32, 3, padding=1),
                    nn.ReLU(),
                    nn.AdaptiveAvgPool2d((4, 4))
                )

            def forward(self, x):
                return self.features(x)

        self.cnn_model = FallbackCNN().to(self.device).eval()
        self.lstm_model = nn.Identity()  # Pass-through
        self.classifier = nn.Linear(32*4*4, 7).to(self.device).eval()
        logger.info("Fallback micro-expression models created")

    def _extract_face_roi(self, frame: np.ndarray) -> np.ndarray:
        """Extract face region for micro-expression analysis"""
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
        face_roi = frame[y:y+h, x:x+w]

        return face_roi

    def _preprocess_face(self, face_roi: np.ndarray) -> torch.Tensor:
        """Preprocess face ROI for CNN input"""
        transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize((128, 128)),  # Standard size for facial analysis
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
        ])

        face_rgb = cv2.cvtColor(face_roi, cv2.COLOR_BGR2RGB)
        tensor = transform(face_rgb).unsqueeze(0).to(self.device)
        return tensor

    def _analyze_emotions(self, face_tensor: torch.Tensor) -> np.ndarray:
        """Analyze emotions from face tensor"""
        try:
            with torch.no_grad():
                # Extract spatial features
                spatial_features = self.cnn_model(face_tensor)
                spatial_features = spatial_features.view(spatial_features.size(0), -1)

                # For single frame, create sequence of length 1
                sequence_features = spatial_features.unsqueeze(1)  # (batch, seq_len=1, features)

                # Temporal analysis (even for single frame)
                temporal_features = self.lstm_model(sequence_features)

                # Classify emotions
                emotion_logits = self.classifier(temporal_features)
                emotion_probs = torch.softmax(emotion_logits, dim=1)

                return emotion_probs.cpu().numpy().squeeze()

        except Exception as e:
            logger.error(f"Emotion analysis failed: {e}")
            return np.ones(7) / 7  # Uniform distribution as fallback

    def _detect_micro_expressions(self, emotion_sequence: list) -> float:
        """Detect micro-expressions from emotion sequence"""
        if len(emotion_sequence) < 3:
            return 0.0

        try:
            # Calculate emotion variability (micro-expressions show rapid changes)
            emotion_array = np.array(emotion_sequence)

            # Calculate frame-to-frame differences
            differences = np.abs(np.diff(emotion_array, axis=0))

            # Micro-expressions are characterized by:
            # 1. Rapid onset (< 0.5 seconds)
            # 2. Short duration (0.5-1 second)
            # 3. Low intensity
            # 4. Involuntary nature

            # Calculate variability metrics
            mean_difference = np.mean(differences)
            max_difference = np.max(differences)
            std_difference = np.std(differences)

            # Micro-expression score based on variability
            # Higher variability suggests more micro-expressions
            variability_score = (mean_difference + 0.5 * max_difference + 0.3 * std_difference) / 3.0

            # Normalize to 0-1 range (higher = more micro-expressions detected)
            micro_exp_score = min(variability_score * 2.0, 1.0)

            return micro_exp_score

        except Exception as e:
            logger.error(f"Micro-expression detection failed: {e}")
            return 0.0

    def _extract_frames(self, video_data: bytes) -> list:
        """Extract frames from video"""
        nparr = np.frombuffer(video_data, np.uint8)
        video = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if video is None:
            return []

        # For demo: return multiple frames for temporal analysis
        return [video] * 10

    async def analyze(self, video_data: bytes) -> float:
        """
        Analyze micro-expressions for emotion authenticity
        Returns: micro-expression anomaly score (0.0-1.0, higher = more suspicious)
        """
        try:
            frames = self._extract_frames(video_data)

            if len(frames) < 3:
                return 0.5

            emotion_sequence = []

            # Analyze emotions in temporal sequence
            for frame in frames[:10]:  # Limit processing
                face_roi = self._extract_face_roi(frame)
                face_tensor = self._preprocess_face(face_roi)
                emotion_probs = self._analyze_emotions(face_tensor)
                emotion_sequence.append(emotion_probs)

            # Detect micro-expressions
            micro_exp_score = self._detect_micro_expressions(emotion_sequence)

            # For polygraph-like analysis, high micro-expression activity
            # might indicate stress/deception, but also normal emotional processing
            # We use it as an anomaly indicator when combined with other signals

            return float(micro_exp_score)

        except Exception as e:
            logger.error(f"Micro-expression analysis failed: {e}")
            return 0.5
