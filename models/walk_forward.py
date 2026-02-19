import numpy as np
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
from utils.logger import get_logger
from models.ml_model import MLModel


class WalkForwardOptimizer:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("WalkForward")
        self.results = []

    def run(self, X, y, n_splits=5, train_ratio=0.7):
        total = len(X)
        if total < 100:
            self.logger.warning(f"Not enough data: {total}")
            return {'overall_accuracy': 0, 'is_valid': False}

        window_size = total // n_splits
        train_size = int(window_size * train_ratio)

        self.logger.info(f"Walk-Forward: {n_splits} splits, window={window_size}, train={train_size}")

        all_preds = []
        all_actual = []
        self.results = []

        for i in range(n_splits):
            start = i * window_size
            train_end = start + train_size
            test_end = min(start + window_size, total)

            if train_end >= total or test_end <= train_end:
                continue

            X_train = X[start:train_end]
            y_train = y[start:train_end]
            X_test = X[train_end:test_end]
            y_test = y[train_end:test_end]

            if len(X_test) < 5 or len(np.unique(y_train)) < 2:
                continue

            model = MLModel(self.config)
            if len(X_train) >= 50:
                model.train(X_train, y_train)
            else:
                continue

            if model.is_trained:
                X_test_scaled = model.scaler.transform(X_test)
                preds = model.model.predict(X_test_scaled)

                acc = accuracy_score(y_test, preds)
                all_preds.extend(preds)
                all_actual.extend(y_test)

                try:
                    prec = precision_score(y_test, preds, zero_division=0)
                    rec = recall_score(y_test, preds, zero_division=0)
                    f1 = f1_score(y_test, preds, zero_division=0)
                except:
                    prec = rec = f1 = 0

                self.results.append({
                    'split': i,
                    'train_size': len(X_train),
                    'test_size': len(X_test),
                    'accuracy': acc,
                    'precision': prec,
                    'recall': rec,
                    'f1': f1
                })

                self.logger.info(
                    f"  Split {i}: acc={acc:.4f} prec={prec:.4f} rec={rec:.4f} f1={f1:.4f}"
                )

        if not all_preds:
            return {'overall_accuracy': 0, 'is_valid': False}

        overall_acc = accuracy_score(all_actual, all_preds)
        is_overfitting = self._check_overfitting()

        self.logger.info(f"Overall accuracy: {overall_acc:.4f}")
        if is_overfitting:
            self.logger.warning("⚠️ Possible overfitting detected!")

        return {
            'overall_accuracy': overall_acc,
            'split_results': self.results,
            'is_overfitting': is_overfitting,
            'is_valid': overall_acc > 0.52 and not is_overfitting,
            'consistency': np.std([r['accuracy'] for r in self.results]) if self.results else 1
        }

    def _check_overfitting(self):
        if len(self.results) < 3:
            return False
        accs = [r['accuracy'] for r in self.results]
        trend = np.polyfit(range(len(accs)), accs, 1)[0]
        variance = np.var(accs)

        if variance > 0.08:
            return True
        if trend < -0.08:
            return True
        if max(accs) - min(accs) > 0.3:
            return True
        return False
