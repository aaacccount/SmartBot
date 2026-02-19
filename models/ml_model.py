import numpy as np
import os
import joblib
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from utils.logger import get_logger


class MLModel:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("MLModel")
        self.model_type = config.get("ml", {}).get("model_type", "ensemble")
        self.model = None
        self.scaler = StandardScaler()
        self.is_trained = False
        self.feature_names = []
        self._ensemble = None

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.model_dir = os.path.join(base_dir, "saved_models")
        os.makedirs(self.model_dir, exist_ok=True)

        if self.model_type == "ensemble":
            try:
                from models.ensemble_model import EnsembleModel
                self._ensemble = EnsembleModel(config)
            except Exception as e:
                self.logger.warning(f"Ensemble init failed: {e}, using RF")
                self.model_type = "random_forest"

    def _create_model(self):
        if self.model_type == "random_forest":
            return RandomForestClassifier(
                n_estimators=150, max_depth=8,
                min_samples_split=10, min_samples_leaf=5,
                random_state=42, n_jobs=4
            )
        elif self.model_type == "gradient_boosting":
            return GradientBoostingClassifier(
                n_estimators=100, max_depth=5,
                learning_rate=0.1, random_state=42
            )
        return RandomForestClassifier(n_estimators=100, random_state=42)

    def train(self, X, y, feature_names=None):
        if feature_names is not None:
            self.feature_names = list(feature_names)

        if len(X) < 50:
            self.logger.warning(f"Not enough samples: {len(X)}")
            return False

        if self._ensemble:
            try:
                self.logger.info("Training Ensemble...")
                success = self._ensemble.train(X, y)
                if success:
                    self.is_trained = True
                    self.logger.info("Ensemble trained OK")
                    return True
                self.logger.warning("Ensemble failed, fallback to RF")
            except Exception as e:
                self.logger.warning(f"Ensemble error: {e}, fallback to RF")

        self.logger.info("Training RandomForest...")
        self.model = self._create_model()
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled, y)
        self.is_trained = True
        acc = self.model.score(X_scaled, y)
        self.logger.info(f"RF trained: accuracy={acc:.4f}, samples={len(X)}")
        return True

    def predict(self, features):
        if not self.is_trained:
            return 0

        if self._ensemble and self._ensemble.is_trained:
            return self._ensemble.predict(features)

        if self.model is None:
            return 0

        X = self._prepare_input(features)
        X_scaled = self.scaler.transform(X)
        return self.model.predict(X_scaled)[0]

    def predict_confidence(self, features):
        if not self.is_trained:
            return 0.5

        if self._ensemble and self._ensemble.is_trained:
            return self._ensemble.predict_confidence(features)

        if self.model is None:
            return 0.5

        X = self._prepare_input(features)
        X_scaled = self.scaler.transform(X)
        proba = self.model.predict_proba(X_scaled)[0]
        return float(max(proba))

    def _prepare_input(self, features):
        if isinstance(features, dict):
            if self.feature_names:
                vals = [features.get(f, 0) for f in self.feature_names]
            else:
                vals = list(features.values())
            return np.array([vals])
        X = np.array(features)
        if X.ndim == 1:
            return X.reshape(1, -1)
        return X

    def save(self, name="smc_model"):
        if not self.is_trained:
            self.logger.warning("Not trained, cannot save")
            return

        if self.feature_names:
            joblib.dump(self.feature_names,
                       os.path.join(self.model_dir, "feature_names.joblib"))

        if self._ensemble and self._ensemble.is_trained:
            self._ensemble.save("ensemble_model")
            self.logger.info("Ensemble saved")
        elif self.model:
            joblib.dump(self.model, os.path.join(self.model_dir, f"{name}.joblib"))
            joblib.dump(self.scaler, os.path.join(self.model_dir, f"{name}_scaler.joblib"))
            self.logger.info(f"RF model saved: {name}")

    def load(self, name="smc_model"):
        fn_path = os.path.join(self.model_dir, "feature_names.joblib")
        if os.path.exists(fn_path):
            try:
                self.feature_names = joblib.load(fn_path)
            except:
                pass

        if self._ensemble:
            if self._ensemble.load("ensemble_model"):
                self.is_trained = True
                self.logger.info("Ensemble loaded")
                return True

        model_path = os.path.join(self.model_dir, f"{name}.joblib")
        scaler_path = os.path.join(self.model_dir, f"{name}_scaler.joblib")

        if os.path.exists(model_path) and os.path.exists(scaler_path):
            try:
                self.model = joblib.load(model_path)
                self.scaler = joblib.load(scaler_path)
                self.is_trained = True
                self.logger.info(f"RF model loaded: {name}")
                return True
            except Exception as e:
                self.logger.warning(f"Load failed: {e}")

        self.logger.warning(f"No model found: {name}")
        return False
