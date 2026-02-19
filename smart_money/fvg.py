"""
╔══════════════════════════════════════════════════════════════╗
║         FVG - Fair Value Gap / ناکارآمدی بازار              ║
║   Bullish FVG + Bearish FVG + Partial Fill + Inversion      ║
╚══════════════════════════════════════════════════════════════╝
"""

import numpy as np
import pandas as pd
from typing import List, Optional
from dataclasses import dataclass
from enum import Enum
from loguru import logger


class FVGType(Enum):
    BULLISH  = "bullish"   # شکاف صعودی - حمایت
    BEARISH  = "bearish"   # شکاف نزولی - مقاومت


class FVGStatus(Enum):
    OPEN      = "open"       # باز و معتبر
    PARTIAL   = "partial"    # نیمه پر شده
    FILLED    = "filled"     # کاملاً پر شده
    INVERTED  = "inverted"   # برعکس شده


@dataclass
class FVG:
    type: FVGType
    status: FVGStatus
    top: float
    bottom: float
    candle_index: int         # ایندکس کندل وسط
    timestamp: int
    size_pct: float           # اندازه به درصد
    strength: float           # 0-100
    filled_pct: float         # درصد پر شده
    timeframe: str = ""
    consecutive: bool = False  # FVG متوالی؟

    @property
    def mid(self) -> float:
        return (self.top + self.bottom) / 2

    @property
    def is_valid(self) -> bool:
        return self.status in [FVGStatus.OPEN, FVGStatus.PARTIAL]

    def contains_price(self, price: float) -> bool:
        return self.bottom <= price <= self.top

    def distance_to_price(self, price: float) -> float:
        if price > self.top:
            return price - self.top
        elif price < self.bottom:
            return self.bottom - price
        return 0.0


class FVGDetector:
    """
    شناسایی Fair Value Gaps:

    Bullish FVG:
        low[i+1] > high[i-1]
        شکاف بین کندل ۱ و ۳

    Bearish FVG:
        high[i+1] < low[i-1]
        شکاف بین کندل ۱ و ۳

    Inversion FVG:
        وقتی FVG کاملاً شکسته می‌شه، برعکس عمل می‌کنه
    """

    def __init__(
        self,
        min_size_pct: float = 0.05,
        valid_bars: int = 50,
        lookback: int = 200
    ):
        self.min_size_pct = min_size_pct / 100
        self.valid_bars   = valid_bars
        self.lookback     = lookback

    def detect(self, df: pd.DataFrame, timeframe: str = "") -> List[FVG]:
        if len(df) < 5:
            return []

        fvgs = []
        n    = len(df)
        look = min(self.lookback, n - 3)

        for i in range(n - look, n - 2):
            prev = df.iloc[i - 1] if i > 0 else None
            curr = df.iloc[i]
            nxt  = df.iloc[i + 1]
            if prev is None:
                continue

            # ─── Bullish FVG ──────────────────────────────
            if float(nxt["low"]) > float(prev["high"]):
                size = float(nxt["low"]) - float(prev["high"])
                mid  = (float(nxt["low"]) + float(prev["high"])) / 2
                size_pct = size / (mid + 1e-10)

                if size_pct >= self.min_size_pct:
                    strength = self._calc_strength(df, i, "bullish", size_pct)
                    fvgs.append(FVG(
                        type=FVGType.BULLISH,
                        status=FVGStatus.OPEN,
                        top=float(nxt["low"]),
                        bottom=float(prev["high"]),
                        candle_index=i,
                        timestamp=int(curr["timestamp"]),
                        size_pct=round(size_pct * 100, 3),
                        strength=strength,
                        filled_pct=0.0,
                        timeframe=timeframe,
                        consecutive=self._check_consecutive(df, i, "bullish")
                    ))

            # ─── Bearish FVG ──────────────────────────────
            elif float(nxt["high"]) < float(prev["low"]):
                size = float(prev["low"]) - float(nxt["high"])
                mid  = (float(prev["low"]) + float(nxt["high"])) / 2
                size_pct = size / (mid + 1e-10)

                if size_pct >= self.min_size_pct:
                    strength = self._calc_strength(df, i, "bearish", size_pct)
                    fvgs.append(FVG(
                        type=FVGType.BEARISH,
                        status=FVGStatus.OPEN,
                        top=float(prev["low"]),
                        bottom=float(nxt["high"]),
                        candle_index=i,
                        timestamp=int(curr["timestamp"]),
                        size_pct=round(size_pct * 100, 3),
                        strength=strength,
                        filled_pct=0.0,
                        timeframe=timeframe,
                        consecutive=self._check_consecutive(df, i, "bearish")
                    ))

        fvgs = self._update_status(fvgs, df)
        fvgs = self._filter(fvgs, df)
        return fvgs

    def get_nearest_fvg(
        self,
        df: pd.DataFrame,
        fvg_type: FVGType,
        current_price: float
    ) -> Optional[FVG]:
        fvgs = [f for f in self.detect(df) if f.type == fvg_type and f.is_valid]
        if not fvgs:
            return None
        if fvg_type == FVGType.BULLISH:
            below = [f for f in fvgs if f.top < current_price]
            return max(below, key=lambda x: x.top) if below else None
        else:
            above = [f for f in fvgs if f.bottom > current_price]
            return min(above, key=lambda x: x.bottom) if above else None

    def _update_status(self, fvgs: List[FVG], df: pd.DataFrame) -> List[FVG]:
        for fvg in fvgs:
            future = df.iloc[fvg.candle_index + 2:]
            if future.empty:
                continue

            max_fill = 0.0
            inverted = False

            for _, row in future.iterrows():
                low   = float(row["low"])
                high  = float(row["high"])
                close = float(row["close"])

                if fvg.type == FVGType.BULLISH:
                    if low <= fvg.top:
                        penetration = fvg.top - max(low, fvg.bottom)
                        fill_pct    = penetration / (fvg.top - fvg.bottom + 1e-10)
                        max_fill    = max(max_fill, fill_pct)

                        if close < fvg.bottom:
                            inverted = True
                            break

                elif fvg.type == FVGType.BEARISH:
                    if high >= fvg.bottom:
                        penetration = min(high, fvg.top) - fvg.bottom
                        fill_pct    = penetration / (fvg.top - fvg.bottom + 1e-10)
                        max_fill    = max(max_fill, fill_pct)

                        if close > fvg.top:
                            inverted = True
                            break

            fvg.filled_pct = round(max_fill * 100, 1)

            if inverted:
                fvg.status = FVGStatus.INVERTED
            elif max_fill >= 1.0:
                fvg.status = FVGStatus.FILLED
            elif max_fill >= 0.5:
                fvg.status = FVGStatus.PARTIAL

        return fvgs

    def _check_consecutive(self, df: pd.DataFrame, i: int, direction: str) -> bool:
        """FVG متوالی (Propulsion Block)"""
        if i < 3:
            return False
        if direction == "bullish":
            return float(df["low"].iloc[i]) > float(df["high"].iloc[i - 3])
        else:
            return float(df["high"].iloc[i]) < float(df["low"].iloc[i - 3])

    def _calc_strength(self, df: pd.DataFrame, i: int, direction: str, size_pct: float) -> float:
        vol_avg  = df["volume"].iloc[max(0, i-10):i+2].mean()
        vol_curr = float(df["volume"].iloc[i])
        vol_score = min(vol_curr / (vol_avg + 1e-10) / 2, 1.0)
        size_score = min(size_pct * 50, 1.0)
        return round((vol_score * 0.5 + size_score * 0.5) * 100, 1)

    def _filter(self, fvgs: List[FVG], df: pd.DataFrame) -> List[FVG]:
        current = float(df["close"].iloc[-1])
        valid   = [f for f in fvgs if f.status in [FVGStatus.OPEN, FVGStatus.PARTIAL, FVGStatus.INVERTED]]
        # فقط نزدیک‌ها
        near = [f for f in valid if f.distance_to_price(current) / (current + 1e-10) < 0.10]
        return sorted(near, key=lambda x: x.strength, reverse=True)

