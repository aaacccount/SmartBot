"""
╔══════════════════════════════════════════════════════════════╗
║         BOS / CHoCH - شکست ساختار                          ║
║   Break of Structure + Change of Character                  ║
╚══════════════════════════════════════════════════════════════╝
"""

import numpy as np
import pandas as pd
from typing import List, Optional, Dict
from dataclasses import dataclass
from enum import Enum
from loguru import logger

from smart_money.market_structure import (
    MarketStructureAnalyzer, MarketStructure,
    SwingPoint, SwingType, MarketBias
)


class BreakType(Enum):
    BOS   = "BOS"    # Break of Structure - ادامه روند
    CHOCH = "CHoCH"  # Change of Character - برگشت احتمالی
    NONE  = "NONE"


@dataclass
class StructureBreak:
    type: BreakType
    direction: str          # "bullish" / "bearish"
    break_price: float      # قیمت شکست
    broken_level: float     # سطح شکسته‌شده
    candle_index: int
    timestamp: int
    confirmed: bool         # با کلوز تأیید شده؟
    volume_spike: bool      # حجم بالا در شکست؟
    retest_zone: tuple      # ناحیه ریتست
    strength: float         # 0-100


class BOSCHoCHDetector:
    """
    شناسایی BOS و CHoCH:

    BOS (Break of Structure):
        - در روند صعودی: شکست HH قبلی → ادامه صعود
        - در روند نزولی: شکست LL قبلی → ادامه نزول

    CHoCH (Change of Character):
        - در روند صعودی: شکست HL قبلی → احتمال برگشت
        - در روند نزولی: شکست LH قبلی → احتمال برگشت
    """

    def __init__(self, lookback: int = 50, vol_spike_ratio: float = 1.5):
        self.lookback       = lookback
        self.vol_spike_ratio = vol_spike_ratio
        self.ms_analyzer    = MarketStructureAnalyzer()

    def detect(self, df: pd.DataFrame) -> List[StructureBreak]:
        if len(df) < 30:
            return []

        ms      = self.ms_analyzer.analyze(df)
        breaks  = []

        # BOS صعودی - شکست بالای HH
        if ms.last_hh:
            bos = self._check_break(
                df, ms.last_hh,
                direction="bullish",
                break_type_if_with_trend=BreakType.BOS,
                break_type_if_counter=BreakType.CHOCH,
                bias=ms.bias,
                is_high_break=True
            )
            if bos:
                breaks.append(bos)

        # BOS نزولی - شکست زیر LL
        if ms.last_ll:
            bos = self._check_break(
                df, ms.last_ll,
                direction="bearish",
                break_type_if_with_trend=BreakType.BOS,
                break_type_if_counter=BreakType.CHOCH,
                bias=ms.bias,
                is_high_break=False
            )
            if bos:
                breaks.append(bos)

        # CHoCH صعودی - شکست زیر HL در روند نزولی
        if ms.last_hl and ms.bias == MarketBias.BEARISH:
            choch = self._check_break(
                df, ms.last_hl,
                direction="bullish",
                break_type_if_with_trend=BreakType.CHOCH,
                break_type_if_counter=BreakType.BOS,
                bias=ms.bias,
                is_high_break=True
            )
            if choch:
                breaks.append(choch)

        # CHoCH نزولی - شکست بالای LH در روند صعودی
        if ms.last_lh and ms.bias == MarketBias.BULLISH:
            choch = self._check_break(
                df, ms.last_lh,
                direction="bearish",
                break_type_if_with_trend=BreakType.CHOCH,
                break_type_if_counter=BreakType.BOS,
                bias=ms.bias,
                is_high_break=False
            )
            if choch:
                breaks.append(choch)

        return sorted(breaks, key=lambda x: x.candle_index)

    def get_latest_break(self, df: pd.DataFrame) -> Optional[StructureBreak]:
        breaks = self.detect(df)
        return breaks[-1] if breaks else None

    def _check_break(
        self,
        df: pd.DataFrame,
        level: float,
        direction: str,
        break_type_if_with_trend: BreakType,
        break_type_if_counter: BreakType,
        bias: MarketBias,
        is_high_break: bool
    ) -> Optional[StructureBreak]:

        recent = df.tail(self.lookback)
        if recent.empty:
            return None

        for i in range(len(recent) - 1, max(0, len(recent) - 20), -1):
            row = recent.iloc[i]

            # چک شکست
            if is_high_break:
                broke = float(row["close"]) > level
            else:
                broke = float(row["close"]) < level

            if not broke:
                continue

            # نوع شکست
            if direction == "bullish" and bias == MarketBias.BULLISH:
                btype = break_type_if_with_trend
            elif direction == "bearish" and bias == MarketBias.BEARISH:
                btype = break_type_if_with_trend
            else:
                btype = break_type_if_counter

            # حجم
            vol_avg   = recent["volume"].mean()
            vol_curr  = float(row["volume"])
            vol_spike = vol_curr > vol_avg * self.vol_spike_ratio

            # قدرت
            strength = self._calc_strength(
                float(row["close"]), level,
                vol_curr, vol_avg, vol_spike
            )

            # ناحیه ریتست
            atr_val = float(df["atr"].iloc[-1]) if "atr" in df.columns else level * 0.001
            if is_high_break:
                retest_zone = (level - atr_val * 0.5, level + atr_val * 0.5)
            else:
                retest_zone = (level - atr_val * 0.5, level + atr_val * 0.5)

            idx = len(df) - len(recent) + i

            return StructureBreak(
                type=btype,
                direction=direction,
                break_price=float(row["close"]),
                broken_level=level,
                candle_index=idx,
                timestamp=int(row["timestamp"]),
                confirmed=True,
                volume_spike=vol_spike,
                retest_zone=retest_zone,
                strength=strength
            )

        return None

    def _calc_strength(
        self,
        close: float,
        level: float,
        vol: float,
        vol_avg: float,
        spike: bool
    ) -> float:
        penetration = abs(close - level) / (level + 1e-10) * 100
        pen_score   = min(penetration / 2.0, 1.0)
        vol_score   = min(vol / (vol_avg + 1e-10) / 3.0, 1.0)
        spike_bonus = 0.2 if spike else 0.0
        return round(min((pen_score * 0.5 + vol_score * 0.3 + spike_bonus) * 100, 100), 1)

