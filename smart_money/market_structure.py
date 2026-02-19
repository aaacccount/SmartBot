"""
╔══════════════════════════════════════════════════════════════╗
║         MARKET STRUCTURE - ساختار بازار                     ║
║   Swing High/Low + HH/HL/LH/LL + Trend Detection           ║
╚══════════════════════════════════════════════════════════════╝
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger


class MarketBias(Enum):
    BULLISH    = "bullish"
    BEARISH    = "bearish"
    NEUTRAL    = "neutral"
    RANGING    = "ranging"

class SwingType(Enum):
    HIGH = "high"
    LOW  = "low"

@dataclass
class SwingPoint:
    index: int
    price: float
    type: SwingType
    timestamp: int
    strength: float = 0.0      # قدرت سوئینگ
    broken: bool = False

@dataclass
class StructurePoint:
    index: int
    price: float
    label: str          # HH / HL / LH / LL
    timestamp: int
    confirmed: bool = False

@dataclass
class MarketStructure:
    bias: MarketBias
    swings: List[SwingPoint]
    structure_points: List[StructurePoint]
    last_hh: Optional[float]
    last_hl: Optional[float]
    last_lh: Optional[float]
    last_ll: Optional[float]
    trend_strength: float       # 0-100
    current_leg_pct: float      # درصد حرکت جاری


class MarketStructureAnalyzer:
    """
    تحلیل ساختار بازار:
    - شناسایی Swing High/Low
    - تشخیص HH, HL, LH, LL
    - تعیین بایاس بازار
    - قدرت روند
    """

    def __init__(self, pivot_bars: int = 5, min_swing_pct: float = 0.3):
        self.pivot_bars    = pivot_bars
        self.min_swing_pct = min_swing_pct / 100

    def analyze(self, df: pd.DataFrame) -> MarketStructure:
        if df.empty or len(df) < self.pivot_bars * 3:
            return self._empty_structure()

        swings = self._find_swings(df)
        if len(swings) < 4:
            return self._empty_structure()

        structure_points = self._label_structure(swings)
        bias             = self._determine_bias(structure_points)
        trend_strength   = self._calc_trend_strength(df, bias)
        current_leg      = self._calc_current_leg(df, swings)

        lasts = self._get_last_levels(structure_points)

        return MarketStructure(
            bias=bias,
            swings=swings,
            structure_points=structure_points,
            last_hh=lasts.get("HH"),
            last_hl=lasts.get("HL"),
            last_lh=lasts.get("LH"),
            last_ll=lasts.get("LL"),
            trend_strength=trend_strength,
            current_leg_pct=current_leg
        )

    # ───────────────────────────────────────────────────────
    def _find_swings(self, df: pd.DataFrame) -> List[SwingPoint]:
        swings = []
        n      = len(df)
        pb     = self.pivot_bars

        for i in range(pb, n - pb):
            window_h = df["high"].iloc[i - pb: i + pb + 1]
            window_l = df["low"].iloc[i - pb: i + pb + 1]

            # Swing High
            if df["high"].iloc[i] == window_h.max():
                # چک حداقل اندازه
                avg_price = df["close"].iloc[i]
                left_low  = df["low"].iloc[i - pb: i].min()
                swing_pct = (df["high"].iloc[i] - left_low) / avg_price

                if swing_pct >= self.min_swing_pct:
                    strength = self._swing_strength(df, i, SwingType.HIGH)
                    swings.append(SwingPoint(
                        index=i,
                        price=float(df["high"].iloc[i]),
                        type=SwingType.HIGH,
                        timestamp=int(df["timestamp"].iloc[i]),
                        strength=strength
                    ))

            # Swing Low
            elif df["low"].iloc[i] == window_l.min():
                avg_price = df["close"].iloc[i]
                left_high = df["high"].iloc[i - pb: i].max()
                swing_pct = (left_high - df["low"].iloc[i]) / avg_price

                if swing_pct >= self.min_swing_pct:
                    strength = self._swing_strength(df, i, SwingType.LOW)
                    swings.append(SwingPoint(
                        index=i,
                        price=float(df["low"].iloc[i]),
                        type=SwingType.LOW,
                        timestamp=int(df["timestamp"].iloc[i]),
                        strength=strength
                    ))

        # مرتب‌سازی و فیلتر تکراری
        swings = sorted(swings, key=lambda x: x.index)
        swings = self._filter_consecutive(swings)
        return swings

    def _filter_consecutive(self, swings: List[SwingPoint]) -> List[SwingPoint]:
        """حذف سوئینگ‌های پشت‌سرهم هم‌نوع"""
        if not swings:
            return []
        filtered = [swings[0]]
        for s in swings[1:]:
            if s.type != filtered[-1].type:
                filtered.append(s)
            else:
                # نگه داشتن قوی‌تر
                if s.type == SwingType.HIGH and s.price > filtered[-1].price:
                    filtered[-1] = s
                elif s.type == SwingType.LOW and s.price < filtered[-1].price:
                    filtered[-1] = s
        return filtered

    def _swing_strength(self, df: pd.DataFrame, i: int, stype: SwingType) -> float:
        """قدرت سوئینگ بر اساس حجم و فاصله"""
        pb = self.pivot_bars
        vol_at   = df["volume"].iloc[i]
        vol_avg  = df["volume"].iloc[max(0, i - pb): i + pb].mean()
        vol_score = min(vol_at / (vol_avg + 1e-10), 3.0) / 3.0

        # فاصله از سوئینگ قبلی
        price = df["high"].iloc[i] if stype == SwingType.HIGH else df["low"].iloc[i]
        ref   = df["low"].iloc[max(0, i-pb):i].min() if stype == SwingType.HIGH \
                else df["high"].iloc[max(0, i-pb):i].max()
        dist_score = min(abs(price - ref) / (ref + 1e-10) * 10, 1.0)

        return round((vol_score * 0.4 + dist_score * 0.6) * 100, 1)

    def _label_structure(self, swings: List[SwingPoint]) -> List[StructurePoint]:
        """برچسب‌گذاری HH/HL/LH/LL"""
        points = []
        highs  = [s for s in swings if s.type == SwingType.HIGH]
        lows   = [s for s in swings if s.type == SwingType.LOW]

        # برچسب Highs
        for i in range(1, len(highs)):
            if highs[i].price > highs[i-1].price:
                label = "HH"
            else:
                label = "LH"
            points.append(StructurePoint(
                index=highs[i].index,
                price=highs[i].price,
                label=label,
                timestamp=highs[i].timestamp,
                confirmed=True
            ))

        # برچسب Lows
        for i in range(1, len(lows)):
            if lows[i].price > lows[i-1].price:
                label = "HL"
            else:
                label = "LL"
            points.append(StructurePoint(
                index=lows[i].index,
                price=lows[i].price,
                label=label,
                timestamp=lows[i].timestamp,
                confirmed=True
            ))

        return sorted(points, key=lambda x: x.index)

    def _determine_bias(self, points: List[StructurePoint]) -> MarketBias:
        if len(points) < 4:
            return MarketBias.NEUTRAL

        recent = points[-8:]
        hh_count = sum(1 for p in recent if p.label == "HH")
        hl_count = sum(1 for p in recent if p.label == "HL")
        lh_count = sum(1 for p in recent if p.label == "LH")
        ll_count = sum(1 for p in recent if p.label == "LL")

        bull_score = hh_count + hl_count
        bear_score = lh_count + ll_count

        if bull_score >= bear_score + 2:
            return MarketBias.BULLISH
        elif bear_score >= bull_score + 2:
            return MarketBias.BEARISH
        elif abs(bull_score - bear_score) <= 1:
            return MarketBias.RANGING
        return MarketBias.NEUTRAL

    def _calc_trend_strength(self, df: pd.DataFrame, bias: MarketBias) -> float:
        """قدرت روند 0-100"""
        try:
            adx = df["adx"].iloc[-1] if "adx" in df.columns else 25.0
            adx_score = min(float(adx) / 50.0, 1.0)

            if bias in [MarketBias.BULLISH, MarketBias.BEARISH]:
                return round(adx_score * 100, 1)
            return round(adx_score * 30, 1)
        except:
            return 50.0

    def _calc_current_leg(self, df: pd.DataFrame, swings: List[SwingPoint]) -> float:
        if not swings or len(df) == 0:
            return 0.0
        last_swing = swings[-1]
        current    = float(df["close"].iloc[-1])
        return round((current - last_swing.price) / (last_swing.price + 1e-10) * 100, 2)

    def _get_last_levels(self, points: List[StructurePoint]) -> Dict[str, float]:
        result = {}
        for label in ["HH", "HL", "LH", "LL"]:
            matches = [p for p in points if p.label == label]
            if matches:
                result[label] = matches[-1].price
        return result

    def _empty_structure(self) -> MarketStructure:
        return MarketStructure(
            bias=MarketBias.NEUTRAL,
            swings=[],
            structure_points=[],
            last_hh=None,
            last_hl=None,
            last_lh=None,
            last_ll=None,
            trend_strength=0.0,
            current_leg_pct=0.0
        )

