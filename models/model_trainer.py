import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report
from utils.logger import get_logger
from core.brain import Brain
from models.ml_model import MLModel
from models.feature_engineer import FeatureEngineer


class ModelTrainer:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("ModelTrainer")
        self.brain = Brain(config)
        self.model = MLModel(config)
        self.feature_eng = FeatureEngineer(config)
        self.feature_names = None

    def generate_training_data(self, all_data, lookforward=20):
        X = []
        y = []
        self.feature_names = None

        for symbol in self.config["symbols"]:
            if symbol not in all_data:
                continue

            data = all_data[symbol]
            entry_tf = self.config["timeframes"]["entry"]
            if entry_tf not in data or data[entry_tf].empty:
                continue

            entry_df = data[entry_tf]
            total = len(entry_df)
            # کاهش step برای سرعت بیشتر
            step = max(1, total // 100)

            self.logger.info(f"{symbol}: {total} candles, step={step}")
            generated = 0

            for i in range(50, total - lookforward, step):
                try:
                    sliced_data = {}
                    for tf, df in data.items():
                        if not df.empty:
                            mask = df.index <= entry_df.index[i]
                            sliced_data[tf] = df[mask].tail(100)  # کاهش از 200 به 100

                    result = self.brain.analyze_symbol(symbol, sliced_data)
                    if result is None:
                        continue

                    confluence = result.get("confluence", {})
                    if confluence.get("direction", "neutral") == "neutral":
                        continue

                    entry_slice = sliced_data.get(entry_tf, pd.DataFrame())
                    if entry_slice.empty or len(entry_slice) < 20:
                        continue

                    # فیچرهای ساده و سریع
                    features = self._fast_features(entry_slice, result)
                    if not features:
                        continue

                    if self.feature_names is None:
                        self.feature_names = sorted(features.keys())

                    future = entry_df["close"].iloc[i:i + lookforward]
                    current = entry_df["close"].iloc[i]
                    direction = confluence.get("direction", "long")

                    if direction == "long":
                        max_profit = (future.max() - current) / current
                        max_loss = (current - future.min()) / current
                    else:
                        max_profit = (current - future.min()) / current
                        max_loss = (future.max() - current) / current

                    label = 1 if max_profit > max_loss * 1.5 and max_profit > 0.005 else 0

                    X.append([features.get(f, 0) for f in self.feature_names])
                    y.append(label)
                    generated += 1

                except Exception:
                    continue

            self.logger.info(f"  {symbol}: {generated} samples generated")

        self.logger.info(f"Total: {len(X)} samples")
        if not X:
            return np.array([]), np.array([])
        return np.array(X), np.array(y)

    def _fast_features(self, df, result):
        """فیچرهای سریع بدون محاسبات سنگین"""
        try:
            from utils.helpers import calculate_atr, calculate_rsi
            f = {}

            close = df["close"]
            
            # Price features
            f["rsi"] = calculate_rsi(close, 14).iloc[-1] / 100 if len(close) > 14 else 0.5
            f["close_vs_high"] = (close.iloc[-1] - df["high"].tail(20).max()) / (close.iloc[-1] + 1e-10)
            f["close_vs_low"] = (close.iloc[-1] - df["low"].tail(20).min()) / (close.iloc[-1] + 1e-10)

            # Volume
            vol = df["volume"]
            vol_avg = vol.tail(20).mean()
            f["vol_ratio"] = vol.iloc[-1] / (vol_avg + 1e-10)

            # ATR
            atr = calculate_atr(df, 14)
            f["atr_ratio"] = atr.iloc[-1] / (close.iloc[-1] + 1e-10) if len(df) > 14 else 0

            # EMA
            ema20 = close.ewm(span=20).mean().iloc[-1]
            ema50 = close.ewm(span=50).mean().iloc[-1] if len(close) >= 50 else ema20
            f["price_vs_ema20"] = (close.iloc[-1] - ema20) / (ema20 + 1e-10)
            f["ema_cross"] = 1 if ema20 > ema50 else -1

            # Momentum
            f["mom_5"] = (close.iloc[-1] - close.iloc[-5]) / (close.iloc[-5] + 1e-10) if len(close) > 5 else 0
            f["mom_10"] = (close.iloc[-1] - close.iloc[-10]) / (close.iloc[-10] + 1e-10) if len(close) > 10 else 0

            # Confluence
            confluence = result.get("confluence", {})
            f["confluence_score"] = float(confluence.get("score", 0)) / 20.0
            f["confluence_strength"] = float(confluence.get("strength", 0))
            f["direction"] = 1 if confluence.get("direction") == "long" else -1

            # Analysis
            analysis = result.get("analysis", {})
            higher = analysis.get("higher", {})
            ms = higher.get("market_structure", {})
            trend = ms.get("trend", "neutral")
            f["trend"] = {"bullish": 1, "bearish": -1, "neutral": 0}.get(trend, 0)

            # VP
            vp = result.get("volume_profile")
            if vp:
                f["vp_bias"] = {"bullish_momentum": 1, "mild_bullish": 0.5,
                                "mild_bearish": -0.5, "bearish_momentum": -1}.get(vp.get("bias", ""), 0)
                f["vp_modifier"] = float(vp.get("score_modifier", 0)) / 5.0
            else:
                f["vp_bias"] = 0
                f["vp_modifier"] = 0

            # Candle
            last = df.iloc[-1]
            rng = last["high"] - last["low"]
            if rng > 0:
                f["body_ratio"] = abs(last["close"] - last["open"]) / rng
                f["candle_dir"] = 1 if last["close"] > last["open"] else -1
            else:
                f["body_ratio"] = 0
                f["candle_dir"] = 0

            return f
        except Exception as e:
            return {}

    def train_from_data(self, X, y):
        if len(X) < 50:
            self.logger.warning(f"Not enough: {len(X)} samples")
            return False

        # بررسی تعادل کلاس‌ها
        pos = sum(y)
        neg = len(y) - pos
        self.logger.info(f"Class balance: {pos} positive / {neg} negative ({pos/len(y):.1%})")

        unique = len(set(y))
        stratify = y if unique > 1 else None

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42, stratify=stratify
        )

        self.logger.info(f"Train:{len(X_train)} Test:{len(X_test)} Features:{X.shape[1]}")

        success = self.model.train(X_train, y_train, feature_names=self.feature_names)

        if success:
            try:
                y_pred = []
                for xi in X_test:
                    p = self.model.predict(xi.reshape(1, -1))
                    y_pred.append(p)
                y_pred = np.array(y_pred)
                acc = sum(y_pred == y_test) / len(y_test)
                self.logger.info(f"Test Accuracy: {acc:.4f}")
                self.logger.info(f"\n{classification_report(y_test, y_pred, zero_division=0)}")
            except Exception as e:
                self.logger.warning(f"Eval error: {e}")

            self.model.save()
            self.logger.info("Model saved!")

        return success

    def train(self, all_data):
        X, y = self.generate_training_data(all_data)
        return self.train_from_data(X, y)

    def get_trained_model(self):
        if self.model.is_trained:
            return self.model
        if self.model.load():
            return self.model
        return None
