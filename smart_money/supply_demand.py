"""
╔══════════════════════════════════════════════════════════════╗
║         SUPPLY & DEMAND - عرضه و تقاضا                      ║
║   Base + Drop-Base-Rally + Rally-Base-Drop + Strength       ║
╚══════════════════════════════════════════════════════════════╝
"""

import numpy as np
import pandas as pd
from typing import List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from loguru import logger


class ZoneType(Enum):
    DEMAND = "demand"     # تقاضا - حمایت
    SUPPLY = "supply"     # عرضه - مقاومت


class ZonePattern(Enum):
    DBR  = "Drop-Base-Rally"     # تقاضا
    RBD  = "Rally-Base-Drop"     # عرضه
    DBD  = "Drop-Base-Drop"      # عرضه ضعیف
    RBR  = "Rally-Base-Rally"    # تقاضا ضعیف
    FRESH = "Fresh"              # دست نخورده


class ZoneStatus(Enum):
    FRESH      = "fresh"
    TESTED     = "tested"
    BROKEN     = "broken"
    EXHAUSTED  = "exhausted"


@dataclass
class SDZone:
    type: ZoneType
    pattern: ZonePattern
    status: ZoneStatus
    top: float
    bottom: float
    proximal: float      # نزدیک‌ترین لبه به قیمت
    distal: float        # دورترین لبه
    origin_idx: int
    timestamp: int
    strength: float
    times_tested: int
    risk_reward: float
    timeframe: str = ""
    confirmed: bool = False
    move_before_pct: float = 0.0  # قدرت حرکت قبل از base
    move_after_pct: float  = 0.0  # قدرت حرکت بعد از base

    @property
    def mid(self) -> float:
        return (self.top + self.bottom) / 2

    @property
    def size_pct(self) -> float:
        return (self.top - self.bottom) / (self.mid + 1e-10) * 100

    def contains(self, price: float) -> bool:
        return self.bottom <= price <= self.top

    def distance_pct(self, price: float) -> float:
        if self.contains(price):
            return 0.0
        if price > self.top:
            return (price - self.top) / price * 100
        return (self.bottom - price) / price * 100


class SupplyDemandDetector:
    """
    شناسایی نواحی عرضه و تقاضا:

    DBR (Drop-Base-Rally) = Demand Zone
        ↓ Drop → Consolidation → ↑ Rally

    RBD (Rally-Base-Drop) = Supply Zone
        ↑ Rally → Consolidation → ↓ Drop

    قوانین:
    - هرچه حرکت بعد از base قوی‌تر → zone قوی‌تر
    - هرچه کمتر تست شده → قوی‌تر
    - تازه‌ترین zone در هر ناحیه قیمتی معتبرتر
    """

    def __init__(
        self,
        lookback: int = 300,
        min_move_pct: float = 1.0,
        base_max_candles: int = 10,
        valid_bars: int = 100
    ):
        self.lookback          = lookback
        self.min_move_pct      = min_move_pct / 100
        self.base_max_candles  = base_max_candles
        self.valid_bars        = valid_bars

    def detect(self, df: pd.DataFrame, timeframe: str = "") -> List[SDZone]:
        if len(df) < 30:
            return []

        zones = []
        zones.extend(self._find_demand_zones(df, timeframe))
        zones.extend(self._find_supply_zones(df, timeframe))
        zones = self._update_status(zones, df)
        zones = self._rank_zones(zones, df)
        return zones

    def get_nearest_demand(self, df: pd.DataFrame, price: float) -> Optional[SDZone]:
        zones = [z for z in self.detect(df) if z.type == ZoneType.DEMAND
                 and z.status in [ZoneStatus.FRESH, ZoneStatus.TESTED]
                 and z.top < price]
        return max(zones, key=lambda x: x.top) if zones else None

    def get_nearest_supply(self, df: pd.DataFrame, price: float) -> Optional[SDZone]:
        zones = [z for z in self.detect(df) if z.type == ZoneType.SUPPLY
                 and z.status in [ZoneStatus.FRESH, ZoneStatus.TESTED]
                 and z.bottom > price]
        return min(zones, key=lambda x: x.bottom) if zones else None

    # ───────────────────────────────────────────────────────
    def _find_demand_zones(self, df: pd.DataFrame, tf: str) -> List[SDZone]:
        """DBR - Drop-Base-Rally"""
        zones = []
        n     = len(df)
        look  = min(self.lookback, n - 5)

        for i in range(n - look, n - 5):
            # پیدا کردن base (consolidation)
            base_start, base_end = self._find_base(df, i)
            if base_start is None:
                continue

            # چک Drop قبل از base
            drop_pct = self._measure_move(df, max(0, base_start - 10), base_start, "down")
            if drop_pct < self.min_move_pct:
                continue

            # چک Rally بعد از base
            rally_pct = self._measure_move(df, base_end, min(n-1, base_end + 15), "up")
            if rally_pct < self.min_move_pct:
                continue

            # ساخت zone
            base_df = df.iloc[base_start: base_end + 1]
            top     = float(base_df["high"].max())
            bottom  = float(base_df["low"].min())
            atr     = float(df["atr"].iloc[base_start]) if "atr" in df.columns else top * 0.001

            strength = self._calc_zone_strength(drop_pct, rally_pct, base_end - base_start)
            rr = rally_pct / (drop_pct + 1e-10)

            pattern = ZonePattern.DBR if drop_pct > rally_pct * 0.5 else ZonePattern.RBR

            zones.append(SDZone(
                type=ZoneType.DEMAND,
                pattern=pattern,
                status=ZoneStatus.FRESH,
                top=top,
                bottom=bottom,
                proximal=top,
                distal=bottom,
                origin_idx=base_end,
                timestamp=int(df["timestamp"].iloc[base_end]),
                strength=strength,
                times_tested=0,
                risk_reward=round(rr, 2),
                timeframe=tf,
                move_before_pct=round(drop_pct * 100, 2),
                move_after_pct=round(rally_pct * 100, 2)
            ))

        return zones

    def _find_supply_zones(self, df: pd.DataFrame, tf: str) -> List[SDZone]:
        """RBD - Rally-Base-Drop"""
        zones = []
        n     = len(df)
        look  = min(self.lookback, n - 5)

        for i in range(n - look, n - 5):
            base_start, base_end = self._find_base(df, i)
            if base_start is None:
                continue

            rally_pct = self._measure_move(df, max(0, base_start - 10), base_start, "up")
            if rally_pct < self.min_move_pct:
                continue

            drop_pct = self._measure_move(df, base_end, min(n-1, base_end + 15), "down")
            if drop_pct < self.min_move_pct:
                continue

            base_df  = df.iloc[base_start: base_end + 1]
            top      = float(base_df["high"].max())
            bottom   = float(base_df["low"].min())
            strength = self._calc_zone_strength(rally_pct, drop_pct, base_end - base_start)
            rr = drop_pct / (rally_pct + 1e-10)

            pattern = ZonePattern.RBD

            zones.append(SDZone(
                type=ZoneType.SUPPLY,
                pattern=pattern,
                status=ZoneStatus.FRESH,
                top=top,
                bottom=bottom,
                proximal=bottom,
                distal=top,
                origin_idx=base_end,
                timestamp=int(df["timestamp"].iloc[base_end]),
                strength=strength,
                times_tested=0,
                risk_reward=round(rr, 2),
                timeframe=tf,
                move_before_pct=round(rally_pct * 100, 2),
                move_after_pct=round(drop_pct * 100, 2)
            ))

        return zones

    def _find_base(self, df: pd.DataFrame, start: int) -> Tuple[Optional[int], Optional[int]]:
        """پیدا کردن ناحیه consolidation"""
        n = len(df)
        for base_start in range(start, min(start + 5, n - self.base_max_candles)):
            for base_len in range(2, self.base_max_candles + 1):
                base_end = base_start + base_len
                if base_end >= n:
                    break

                base_df  = df.iloc[base_start: base_end + 1]
                rng      = float(base_df["high"].max()) - float(base_df["low"].min())
                avg      = float(base_df["close"].mean())
                rng_pct  = rng / (avg + 1e-10)

                # consolidation = رنج کم
                if rng_pct < 0.015:  # کمتر از ۱.۵٪
                    return base_start, base_end

        return None, None

    def _measure_move(self, df: pd.DataFrame, start: int, end: int, direction: str) -> float:
        if start >= end or start >= len(df) or end >= len(df):
            return 0.0
        s = float(df["close"].iloc[start])
        if direction == "up":
            e = float(df["high"].iloc[start:end+1].max())
            return (e - s) / (s + 1e-10)
        else:
            e = float(df["low"].iloc[start:end+1].min())
            return (s - e) / (s + 1e-10)

    def _calc_zone_strength(self, move_before: float, move_after: float, base_len: int) -> float:
        move_score  = min((move_before + move_after) * 5, 1.0)
        base_score  = max(0, 1.0 - base_len / self.base_max_candles)
        return round((move_score * 0.7 + base_score * 0.3) * 100, 1)

    def _update_status(self, zones: List[SDZone], df: pd.DataFrame) -> List[SDZone]:
        for zone in zones:
            future = df[df.index > zone.origin_idx]
            test_count = 0
            for _, row in future.iterrows():
                close = float(row["close"])
                low   = float(row["low"])
                high  = float(row["high"])

                if zone.type == ZoneType.DEMAND:
                    if low <= zone.top:
                        test_count += 1
                        if close < zone.bottom:
                            zone.status = ZoneStatus.BROKEN
                            break
                        if test_count >= 3:
                            zone.status = ZoneStatus.EXHAUSTED

                elif zone.type == ZoneType.SUPPLY:
                    if high >= zone.bottom:
                        test_count += 1
                        if close > zone.top:
                            zone.status = ZoneStatus.BROKEN
                            break
                        if test_count >= 3:
                            zone.status = ZoneStatus.EXHAUSTED

            zone.times_tested = test_count
            if zone.status == ZoneStatus.FRESH and test_count > 0:
                zone.status = ZoneStatus.TESTED

        return zones

    def _rank_zones(self, zones: List[SDZone], df: pd.DataFrame) -> List[SDZone]:
        current  = float(df["close"].iloc[-1])
        valid    = [z for z in zones if z.status not in [ZoneStatus.BROKEN, ZoneStatus.EXHAUSTED]]
        near     = [z for z in valid if z.distance_pct(current) < 15.0]
        return sorted(near, key=lambda x: x.strength, reverse=True)

