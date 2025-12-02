import torch
import torch.nn as nn
import numpy as np
import logging
from typing import Dict

logger = logging.getLogger(__name__)

class IntegrityFusionTransformer:
    def __init__(self, device):
        self.device = device
        self.fusion_model = None
        self._load_model()

    def _load_model(self):
        """Load transformer-based fusion model"""
        try:
            self.fusion_model = self._create_fusion_transformer()
            self.fusion_model = self.fusion_model.to(self.device)
            self.fusion_model.eval()

            logger.info("Fusion transformer loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load fusion model: {e}")

    def _create_fusion_transformer(self) -> nn.Module:
        """Create transformer for score fusion"""
        class FusionTransformer(nn.Module):
            def __init__(self, num_features=8, hidden_dim=64):
                super().__init__()

                self.feature_embedding = nn.Linear(num_features, hidden_dim)

                # Simple transformer encoder
                self.transformer = nn.TransformerEncoder(
                    nn.TransformerEncoderLayer(
                        d_model=hidden_dim,
                        nhead=4,
                        dim_feedforward=128,
                        dropout=0.1,
                        batch_first=True
                    ),
                    num_layers=2
                )

                self.fusion_head = nn.Sequential(
                    nn.Linear(hidden_dim, 32),
                    nn.ReLU(),
                    nn.Linear(32, 1),
                    nn.Sigmoid()  # Output 0-1
                )

            def forward(self, x):
                # x: (batch, num_features)
                x = x.unsqueeze(1)  # Add sequence dimension
                x = self.feature_embedding(x)
                x = self.transformer(x)
                x = x.mean(dim=1)  # Global average pooling
                x = self.fusion_head(x)
                return x.squeeze(-1)

        return FusionTransformer()

    def _preprocess_scores(self, scores: Dict[str, float]) -> torch.Tensor:
        """Preprocess individual scores into feature vector"""
        feature_order = [
            'deepfake', 'spoof', 'rppg', 'lip_sync',
            'micro_exp', 'gaze', 'multi_person', 'audio_spoof'
        ]

        features = []
        for key in feature_order:
            score = scores.get(key, 0.5)
            # Convert to anomaly score (higher = more suspicious)
            if key in ['deepfake', 'spoof', 'gaze', 'multi_person', 'audio_spoof']:
                features.append(score)  # Already anomaly scores
            else:
                features.append(1.0 - score)  # Convert quality to anomaly

        return torch.FloatTensor(features).unsqueeze(0).to(self.device)

    def _apply_weights(self, scores: Dict[str, float]) -> Dict[str, float]:
        """Apply domain-specific weights to scores"""
        weights = {
            'deepfake': 0.25,      # High importance
            'spoof': 0.20,         # High importance
            'rppg': 0.15,          # Medium importance
            'lip_sync': 0.15,      # Medium importance
            'micro_exp': 0.10,     # Medium importance
            'gaze': 0.08,          # Lower importance
            'multi_person': 0.05,  # Lower importance
            'audio_spoof': 0.02    # Lowest importance
        }

        weighted_scores = {}
        for key, score in scores.items():
            weight = weights.get(key, 0.1)
            weighted_scores[key] = score * weight

        return weighted_scores

    def _rule_based_fusion(self, scores: Dict[str, float]) -> float:
        """Rule-based fusion as fallback"""
        # Critical indicators
        critical_score = max(
            scores.get('deepfake', 0),
            scores.get('spoof', 0)
        )

        # Behavioral indicators
        behavioral_score = np.mean([
            scores.get('gaze', 0),
            scores.get('micro_exp', 0),
            scores.get('multi_person', 0)
        ])

        # Physiological indicators
        physiological_score = np.mean([
            scores.get('rppg', 0),
            scores.get('lip_sync', 0)
        ])

        # Weighted combination
        final_score = (
            critical_score * 0.4 +
            behavioral_score * 0.3 +
            physiological_score * 0.3
        )

        return min(final_score, 1.0)

    async def fuse_scores(self, scores: Dict[str, float]) -> float:
        """
        Fuse individual integrity scores into final integrity score
        Returns: integrity score (0-100)
        """
        try:
            # Apply domain weights
            weighted_scores = self._apply_weights(scores)

            # Try transformer fusion
            try:
                features = self._preprocess_scores(weighted_scores)

                with torch.no_grad():
                    fused_score = self.fusion_model(features).item()

            except Exception as e:
                logger.warning(f"Transformer fusion failed, using rule-based: {e}")
                fused_score = self._rule_based_fusion(weighted_scores)

            # Convert to 0-100 scale
            integrity_score = (1.0 - fused_score) * 100

            return integrity_score

        except Exception as e:
            logger.error(f"Score fusion failed: {e}")
            return 50.0  # Neutral score
