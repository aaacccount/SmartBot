import numpy as np
import os
import joblib
from sklearn.ensemble import (
    RandomForestClassifier, GradientBoostingClassifier,
    VotingClassifier, ExtraTreesClassifier
)
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import cross_val_score
from utils.logger import get_logger


class EnsembleModel:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("EnsembleML")
        self.scaler = StandardScaler()
        self.is_trained = False
        self.ensemble = None
        self.individual_scores = {}

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.model_dir = os.path.join(base_dir, "saved_models")
        os.makedirs(self.model_dir, exist_ok=True)

    def _create_models(self):
        # بهینه شده برای ARM64
        return {
            'rf': RandomForestClassifier(
                n_estimators=150,      # کاهش از 300
                max_depth=8,           # کاهش از 12
                min_samples_split=10,
                min_samples_leaf=5,
                max_features='sqrt',
                random_state=42,
                n_jobs=4               # محدود به 4 کور
            ),
            'gb': GradientBoostingClassifier(
                n_estimators=100,      # کاهش از 200
                max_depth=5,           # کاهش از 6
                learning_rate=0.05,
                subsample=0.8,
                min_samples_split=10,
                random_state=42
            ),
            'et': ExtraTreesClassifier(
                n_estimators=120,      # کاهش از 250
                max_depth=8,           # کاهش از 12
                min_samples_split=8,
                random_state=42,
                n_jobs=4               # محدود به 4 کور
            ),
            'lr': LogisticRegression(
                max_iter=500,          # کاهش از 1000
                C=0.1,
                random_state=42,
                n_jobs=2
            )
        }

    def train(self, X, y):
        if len(X) < 100:
            self.logger.warning(f"Not enough samples: {len(X)}")
            return False

        self.logger.info(f"Training on {len(X)} samples with {X.shape[1]} features")
        
        X_scaled = self.scaler.fit_transform(X)
        models = self._create_models()

        best_models = []
        for name, model in models.items():
            try:
                self.logger.info(f"  Training {name}...")
                scores = cross_val_score(model, X_scaled, y, cv=3, scoring='accuracy', n_jobs=1)
                score = scores.mean()
                self.individual_scores[name] = {
                    'mean': score,
                    'std': scores.std()
                }
                self.logger.info(f"  {name}: {score:.4f} (+/- {scores.std():.4f})")

                if score > 0.5:
                    best_models.append((name, model))
            except Exception as e:
                self.logger.warning(f"  {name} failed: {e}")

        if not best_models:
            self.logger.error("No models performed above 50%")
            return False

        self.logger.info(f"Building ensemble with {len(best_models)} models...")
        self.ensemble = VotingClassifier(
            estimators=best_models,
            voting='soft',
            n_jobs=2
        )

        self.ensemble.fit(X_scaled, y)

        ensemble_scores = cross_val_score(self.ensemble, X_scaled, y, cv=3, n_jobs=1)
        self.logger.info(f"  Ensemble: {ensemble_scores.mean():.4f} (+/- {ensemble_scores.std():.4f})")

        self.is_trained = True
        return True

    def predict(self, features):
        if not self.is_trained:
            return 0

        X = self._prepare_input(features)
        X_scaled = self.scaler.transform(X)
        return self.ensemble.predict(X_scaled)[0]

    def predict_confidence(self, features):
        if not self.is_trained:
            return 0.5

        X = self._prepare_input(features)
        X_scaled = self.scaler.transform(X)
        proba = self.ensemble.predict_proba(X_scaled)[0]
        return float(max(proba))

    def _prepare_input(self, features):
        if isinstance(features, dict):
            return np.array([list(features.values())])
        return np.array(features).reshape(1, -1)

    def save(self, name="ensemble_model"):
        if not self.is_trained:
            return
        joblib.dump(self.ensemble, os.path.join(self.model_dir, f"{name}.joblib"))
        joblib.dump(self.scaler, os.path.join(self.model_dir, f"{name}_scaler.joblib"))
        joblib.dump(self.individual_scores, os.path.join(self.model_dir, f"{name}_scores.joblib"))
        self.logger.info(f"Ensemble model saved to {self.model_dir}")

    def load(self, name="ensemble_model"):
        try:
            path = os.path.join(self.model_dir, f"{name}.joblib")
            if not os.path.exists(path):
                return False
            self.ensemble = joblib.load(path)
            self.scaler = joblib.load(os.path.join(self.model_dir, f"{name}_scaler.joblib"))
            scores_path = os.path.join(self.model_dir, f"{name}_scores.joblib")
            if os.path.exists(scores_path):
                self.individual_scores = joblib.load(scores_path)
            self.is_trained = True
            self.logger.info("Ensemble model loaded")
            return True
        except Exception as e:
            self.logger.warning(f"Load failed: {e}")
            return False
