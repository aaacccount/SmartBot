"""
╔══════════════════════════════════════════════════════════════╗
║                     CUMULATIVE DELTA                         ║
║   Divergence + Delta Divergence + Volume-Weighted Delta      ║
╚══════════════════════════════════════════════════════════════╝
"""

import pandas as pd
import numpy as np
from typing import Tuple, Dict
from dataclasses import dataclass


@dataclass
class DeltaSignal:
    type: str                # "bullish_div" / "bearish_div" / "hidden_bull" / "hidden_bear"
    strength: float          # 0-100
    price_level: float
    delta_level: float
    timestamp: int


class DeltaAnalyzer:
    """
    تحلیل دلتا پیشرفته:
    - Cumulative Volume Delta
    - Delta Divergence با قیمت
    - Hidden Divergence
    - Absorption Detection
    """

    def __init__(self, lookback: int = 100):
        self.lookback = lookback

    def analyze(self, df: pd.DataFrame) -> Dict:
        if len(df) < 50:
            return {"signals": [], "cumulative_delta": 0, "absorption": False}

        # تقریب دلتا
        close = df["close"].values.astype(float)
        open_ = df["open"].values.astype(float)
        high  = df["high"].values.astype(float)
        low   = df["low"].values.astype(float)
        vol   = df["volume"].values.astype(float)

        delta = np.zeros(len(df))
        for i in range(len(df)):
            price_move = close[i] - open_[i]
            range_ = high[i] - low[i] + 1e-10
            delta[i] = vol[i] * (price_move / range_)

        df = df.copy()
        df["delta"] = delta
        df["cum_delta"] = delta.cumsum()

        signals = []
        signals.extend(self._find_divergence(df))
        signals.extend(self._find_hidden_divergence(df))

        absorption = self._detect_absorption(df)

        return {
            "signals": signals,
            "cumulative_delta": float(df["cum_delta"].iloc[-1]),
            "current_delta": float(delta[-1]),
            "absorption": absorption,
            "delta_trend": "bullish" if delta[-20:].mean() > 0 else "bearish"
        }

    def _find_divergence(self, df: pd.DataFrame) -> List[DeltaSignal]:
        signals = []
        price = df["close"]
        delta = df["cum_delta"]

        # Regular Bullish Divergence
        if price.iloc[-1] < price.iloc[-20:] .min() and delta.iloc[-1] > delta.iloc[-20:].min():
            signals.append(DeltaSignal(
                type="bullish_div",
                strength=85,
                price_level=price.iloc[-1],
                delta_level=delta.iloc[-1],
                timestamp=int(df["timestamp"].iloc[-1])
            ))

        # Regular Bearish Divergence
        if price.iloc[-1] > price.iloc[-20:].max() and delta.iloc[-1] < delta.iloc[-20:].max():
            signals.append(DeltaSignal(
                type="bearish_div",
                strength=85,
                price_level=price.iloc[-1],
                delta_level=delta.iloc[-1],
                timestamp=int(df["timestamp"].iloc[-1])
            ))

        return signals

    def _find_hidden_divergence(self, df: pd.DataFrame) -> List[DeltaSignal]:
        # Hidden divergences - قوی‌تر در روند
        signals = []
        # بعداً اضافه میشه - فعلاً خالی
        return signals

    def _detect_absorption(self, df: pd.DataFrame) -> bool:
        """جذب فشار فروش/خرید"""
        recent = df.tail(10)
        if len(recent) < 10:
            return False

        delta_sum = recent["delta"].sum()
        price_change = recent["close"].iloc[-1] - recent["close"].iloc[0]

        # فروشنده‌ها خسته شدن اما قیمت پایین نیومد
        if delta_sum < 0 and price_change > 0:
            return True
        # خریدارها خسته شدن اما قیمت بالا نرفت
        if delta_sum > 0 and price_change < 0:
            return True

        return False

