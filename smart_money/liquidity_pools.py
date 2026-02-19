"""
╔══════════════════════════════════════════════════════════════╗
║         LIQUIDITY POOLS - استخرهای نقدینگی                  ║
║   Equal H/L + BSL/SSL + Stop Hunt Detection + Sweeps        ║
╚══════════════════════════════════════════════════════════════╝
"""

import numpy as np
import pandas as pd
from typing import List, Optional, Dict, Tuple
from dataclasses import dataclass
from enum import Enum
from loguru import logger


class LiqType(Enum):
    BSL = "BSL"    # Buy Side Liquidity (بالای highs)
    SSL = "SSL"    # Sell Side Liquidity (زیر lows)
    EQH = "EQH"    # Equal Highs
    EQL = "EQL"    # Equal Lows
    PDH = "PDH"    # Previous Day High
    PDL = "PDL"    # Previous Day Low
    PWH = "PWH"    # Previous Week High
    PWL = "PWL"    # Previous Week Low


class LiqStatus(Enum):
    INTACT  = "intact"    # دست نخورده
    SWEPT   = "swept"     # جارو شده
    PARTIAL = "partial"   # نیمه


@dataclass
class LiquidityPool:
    type: LiqType
    status: LiqStatus
    price: float
    zone_top: float
    zone_bottom: float
    strength: float         # 0-100
    touches: int
    timestamp: int
    sweep_timestamp: int = 0
    sweep_price: float = 0.0
    is_stop_hunt: bool = False   # آیا Stop Hunt بوده؟
    reaction_after: str = ""     # واکنش بعد از sweep

    @property
    def is_valid(self) -> bool:
        return self.status == LiqStatus.INTACT


@dataclass
class StopHunt:
    """رویداد Stop Hunt"""
    direction: str          # "bullish_sweep" / "bearish_sweep"
    swept_price: float      # قیمت جارو شده
    low_wick: float
    high_wick: float
    reversal_confirmed: bool
    timestamp: int
    strength: float


class LiquidityAnalyzer:
    """
    تحلیل نقدینگی:
    - Equal Highs/Lows
    - BSL/SSL
    - Previous Day/Week H/L
    - Stop Hunt Detection
    - Liquidity Sweep
    """

    def __init__(
        self,
        lookback: int = 200,
        tolerance: float = 0.001,  # 0.1% برای Equal H/L
        min_touches: int = 2
    ):
        self.lookback     = lookback
        self.tolerance    = tolerance
        self.min_touches  = min_touches

    def analyze(self, df: pd.DataFrame) -> Dict:
        """تحلیل کامل نقدینگی"""
        pools    = []
        pools.extend(self._find_equal_highs(df))
        pools.extend(self._find_equal_lows(df))
        pools.extend(self._find_swing_liquidity(df))
        pools.extend(self._find_daily_weekly_levels(df))

        pools = self._update_status(pools, df)

        sweeps = self._find_stop_hunts(df)
        current = float(df["close"].iloc[-1])

        nearest_bsl = self._get_nearest(pools, LiqType.BSL, current, above=True)
        nearest_ssl = self._get_nearest(pools, LiqType.SSL, current, above=False)

        return {
            "pools": pools,
            "stop_hunts": sweeps,
            "nearest_bsl": nearest_bsl,
            "nearest_ssl": nearest_ssl,
            "total_bsl": len([p for p in pools if p.type == LiqType.BSL and p.is_valid]),
            "total_ssl": len([p for p in pools if p.type == LiqType.SSL and p.is_valid]),
            "recent_sweep": sweeps[-1] if sweeps else None
        }

    # ───────────────────────────────────────────────────────
    def _find_equal_highs(self, df: pd.DataFrame) -> List[LiquidityPool]:
        pools = []
        n     = len(df)
        look  = min(self.lookback, n)
        tol   = self.tolerance

        highs = df["high"].iloc[-look:].values
        ts    = df["timestamp"].iloc[-look:].values
        offset = n - look

        groups = {}
        for i in range(len(highs)):
            h = float(highs[i])
            placed = False
            for key in list(groups.keys()):
                if abs(h - key) / (key + 1e-10) <= tol:
                    groups[key]["count"] += 1
                    groups[key]["indices"].append(i + offset)
                    groups[key]["price"] = max(groups[key]["price"], h)
                    placed = True
                    break
            if not placed:
                groups[h] = {
                    "price": h,
                    "count": 1,
                    "indices": [i + offset],
                    "timestamps": [int(ts[i])]
                }

        for key, val in groups.items():
            if val["count"] >= self.min_touches:
                price = val["price"]
                atr   = float(df["atr"].iloc[-1]) if "atr" in df.columns else price * 0.001
                strength = min(val["count"] * 20, 100)

                pools.append(LiquidityPool(
                    type=LiqType.EQH,
                    status=LiqStatus.INTACT,
                    price=price,
                    zone_top=price + atr * 0.3,
                    zone_bottom=price - atr * 0.3,
                    strength=strength,
                    touches=val["count"],
                    timestamp=val["timestamps"][0] if val.get("timestamps") else 0
                ))

        return pools

    def _find_equal_lows(self, df: pd.DataFrame) -> List[LiquidityPool]:
        pools = []
        n     = len(df)
        look  = min(self.lookback, n)
        tol   = self.tolerance

        lows = df["low"].iloc[-look:].values
        ts   = df["timestamp"].iloc[-look:].values

        groups = {}
        for i in range(len(lows)):
            l = float(lows[i])
            placed = False
            for key in list(groups.keys()):
                if abs(l - key) / (key + 1e-10) <= tol:
                    groups[key]["count"] += 1
                    groups[key]["price"]  = min(groups[key]["price"], l)
                    placed = True
                    break
            if not placed:
                groups[l] = {
                    "price": l,
                    "count": 1,
                    "timestamps": [int(ts[i])]
                }

        for key, val in groups.items():
            if val["count"] >= self.min_touches:
                price = val["price"]
                atr   = float(df["atr"].iloc[-1]) if "atr" in df.columns else price * 0.001
                strength = min(val["count"] * 20, 100)

                pools.append(LiquidityPool(
                    type=LiqType.EQL,
                    status=LiqStatus.INTACT,
                    price=price,
                    zone_top=price + atr * 0.3,
                    zone_bottom=price - atr * 0.3,
                    strength=strength,
                    touches=val["count"],
                    timestamp=val.get("timestamps", [0])[0]
                ))

        return pools

    def _find_swing_liquidity(self, df: pd.DataFrame) -> List[LiquidityPool]:
        """BSL بالای swing highs / SSL زیر swing lows"""
        pools = []
        n     = len(df)
        pb    = 5

        for i in range(pb, n - pb):
            h_win = df["high"].iloc[i-pb: i+pb+1]
            l_win = df["low"].iloc[i-pb: i+pb+1]
            atr   = float(df["atr"].iloc[i]) if "atr" in df.columns else float(df["close"].iloc[i]) * 0.001

            # Swing High → BSL بالا
            if float(df["high"].iloc[i]) == float(h_win.max()):
                price    = float(df["high"].iloc[i])
                strength = self._swing_strength(df, i, "high")
                pools.append(LiquidityPool(
                    type=LiqType.BSL,
                    status=LiqStatus.INTACT,
                    price=price,
                    zone_top=price + atr * 0.2,
                    zone_bottom=price - atr * 0.1,
                    strength=strength,
                    touches=1,
                    timestamp=int(df["timestamp"].iloc[i])
                ))

            # Swing Low → SSL پایین
            if float(df["low"].iloc[i]) == float(l_win.min()):
                price    = float(df["low"].iloc[i])
                strength = self._swing_strength(df, i, "low")
                pools.append(LiquidityPool(
                    type=LiqType.SSL,
                    status=LiqStatus.INTACT,
                    price=price,
                    zone_top=price + atr * 0.1,
                    zone_bottom=price - atr * 0.2,
                    strength=strength,
                    touches=1,
                    timestamp=int(df["timestamp"].iloc[i])
                ))

        return pools

    def _find_daily_weekly_levels(self, df: pd.DataFrame) -> List[LiquidityPool]:
        """PDH/PDL و PWH/PWL"""
        pools = []
        if len(df) < 2:
            return pools

        # PDH/PDL - آخرین روز کامل
        # این ساده‌سازی شده - در production از داده روزانه استفاده کن
        recent_50 = df.tail(50)
        pdh = float(recent_50["high"].max())
        pdl = float(recent_50["low"].min())
        atr = float(df["atr"].iloc[-1]) if "atr" in df.columns else pdh * 0.001

        pools.append(LiquidityPool(
            type=LiqType.PDH,
            status=LiqStatus.INTACT,
            price=pdh,
            zone_top=pdh + atr * 0.3,
            zone_bottom=pdh - atr * 0.3,
            strength=70,
            touches=1,
            timestamp=int(df["timestamp"].iloc[-1])
        ))
        pools.append(LiquidityPool(
            type=LiqType.PDL,
            status=LiqStatus.INTACT,
            price=pdl,
            zone_top=pdl + atr * 0.3,
            zone_bottom=pdl - atr * 0.3,
            strength=70,
            touches=1,
            timestamp=int(df["timestamp"].iloc[-1])
        ))

        return pools

    def _find_stop_hunts(self, df: pd.DataFrame) -> List[StopHunt]:
        """شناسایی Stop Hunt"""
        hunts = []
        n     = len(df)

        for i in range(5, n):
            row   = df.iloc[i]
            close = float(row["close"])
            high  = float(row["high"])
            low   = float(row["low"])
            open_ = float(row["open"])

            rng = high - low
            if rng == 0:
                continue

            upper_wick = high - max(open_, close)
            lower_wick = min(open_, close) - low

            # Bearish Stop Hunt (sweep بالا + برگشت)
            if upper_wick / rng > 0.6 and close < open_:
                recent_high = float(df["high"].iloc[max(0, i-20):i].max())
                if high > recent_high:
                    strength = (upper_wick / rng) * 100
                    hunts.append(StopHunt(
                        direction="bearish_sweep",
                        swept_price=recent_high,
                        low_wick=lower_wick,
                        high_wick=upper_wick,
                        reversal_confirmed=close < open_,
                        timestamp=int(row["timestamp"]),
                        strength=round(strength, 1)
                    ))

            # Bullish Stop Hunt (sweep پایین + برگشت)
            elif lower_wick / rng > 0.6 and close > open_:
                recent_low = float(df["low"].iloc[max(0, i-20):i].min())
                if low < recent_low:
                    strength = (lower_wick / rng) * 100
                    hunts.append(StopHunt(
                        direction="bullish_sweep",
                        swept_price=recent_low,
                        low_wick=lower_wick,
                        high_wick=upper_wick,
                        reversal_confirmed=close > open_,
                        timestamp=int(row["timestamp"]),
                        strength=round(strength, 1)
                    ))

        return hunts[-10:] if hunts else []

    def _update_status(self, pools: List[LiquidityPool], df: pd.DataFrame) -> List[LiquidityPool]:
        for pool in pools:
            future_df = df[df["timestamp"] > pool.timestamp]
            if future_df.empty:
                continue

            for _, row in future_df.iterrows():
                high  = float(row["high"])
                low   = float(row["low"])
                close = float(row["close"])

                if pool.type in [LiqType.BSL, LiqType.EQH, LiqType.PDH, LiqType.PWH]:
                    if high > pool.price:
                        pool.status         = LiqStatus.SWEPT
                        pool.sweep_price    = high
                        pool.sweep_timestamp = int(row["timestamp"])
                        pool.is_stop_hunt   = close < pool.price
                        break

                elif pool.type in [LiqType.SSL, LiqType.EQL, LiqType.PDL, LiqType.PWL]:
                    if low < pool.price:
                        pool.status         = LiqStatus.SWEPT
                        pool.sweep_price    = low
                        pool.sweep_timestamp = int(row["timestamp"])
                        pool.is_stop_hunt   = close > pool.price
                        break

        return pools

    def _get_nearest(
        self,
        pools: List[LiquidityPool],
        ltype: LiqType,
        current: float,
        above: bool
    ) -> Optional[LiquidityPool]:
        valid = [p for p in pools if p.type == ltype and p.is_valid]
        if above:
            candidates = [p for p in valid if p.price > current]
            return min(candidates, key=lambda x: x.price) if candidates else None
        else:
            candidates = [p for p in valid if p.price < current]
            return max(candidates, key=lambda x: x.price) if candidates else None

    def _swing_strength(self, df: pd.DataFrame, i: int, stype: str) -> float:
        vol_avg  = df["volume"].iloc[max(0, i-10):i].mean()
        vol_curr = float(df["volume"].iloc[i])
        return round(min(vol_curr / (vol_avg + 1e-10) / 2, 1.0) * 80 + 20, 1)

