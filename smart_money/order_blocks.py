"""
╔══════════════════════════════════════════════════════════════╗
║         ORDER BLOCKS - بلاک‌های سفارش                       ║
║   Bullish OB + Bearish OB + Breaker + Mitigation            ║
╚══════════════════════════════════════════════════════════════╝
"""

import numpy as np
import pandas as pd
from typing import List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from loguru import logger


class OBType(Enum):
    BULLISH  = "bullish"   # حمایت
    BEARISH  = "bearish"   # مقاومت
    BREAKER  = "breaker"   # OB شکسته‌شده = برعکس


class OBStatus(Enum):
    VALID     = "valid"
    MITIGATED = "mitigated"   # نیمی کار شده
    BROKEN    = "broken"      # کاملاً شکسته
    TESTED    = "tested"      # تست شده


@dataclass
class OrderBlock:
    type: OBType
    status: OBStatus
    top: float
    bottom: float
    origin_candle: int
    timestamp: int
    strength: float         # 0-100
    touches: int            # تعداد تست
    volume: float           # حجم کندل اصلی
    imbalance: bool         # آیا FVG همراه دارد؟
    liquidity_above: bool   # نقدینگی بالا
    liquidity_below: bool   # نقدینگی پایین
    timeframe: str = ""

    @property
    def mid(self) -> float:
        return (self.top + self.bottom) / 2

    @property
    def size(self) -> float:
        return self.top - self.bottom

    @property
    def size_pct(self) -> float:
        return self.size / (self.mid + 1e-10) * 100

    def contains_price(self, price: float) -> bool:
        return self.bottom <= price <= self.top

    def is_above_price(self, price: float) -> bool:
        return self.bottom > price

    def is_below_price(self, price: float) -> bool:
        return self.top < price


class OrderBlockDetector:
    """
    شناسایی Order Blocks:

    Bullish OB:
        آخرین کندل نزولی قبل از حرکت صعودی قوی
        کندلی که باعث BOS رو به بالا شده

    Bearish OB:
        آخرین کندل صعودی قبل از حرکت نزولی قوی
        کندلی که باعث BOS رو به پایین شده

    Breaker Block:
        OB که شکسته شده - الان برعکس عمل می‌کند
    """

    def __init__(
        self,
        lookback: int = 100,
        min_move_pct: float = 0.3,
        min_body_ratio: float = 0.4,
        valid_bars: int = 50
    ):
        self.lookback      = lookback
        self.min_move_pct  = min_move_pct / 100
        self.min_body_ratio = min_body_ratio
        self.valid_bars    = valid_bars

    def detect(self, df: pd.DataFrame, timeframe: str = "") -> List[OrderBlock]:
        if len(df) < 30:
            return []

        obs = []
        obs.extend(self._find_bullish_obs(df, timeframe))
        obs.extend(self._find_bearish_obs(df, timeframe))
        obs = self._update_status(obs, df)
        obs = self._filter_and_sort(obs, df)
        return obs

    def get_nearest_ob(
        self,
        df: pd.DataFrame,
        ob_type: OBType,
        current_price: float
    ) -> Optional[OrderBlock]:
        """نزدیک‌ترین OB به قیمت فعلی"""
        obs = [o for o in self.detect(df) if o.type == ob_type and o.status == OBStatus.VALID]
        if not obs:
            return None
        if ob_type == OBType.BULLISH:
            below = [o for o in obs if o.top < current_price]
            return max(below, key=lambda x: x.top) if below else None
        else:
            above = [o for o in obs if o.bottom > current_price]
            return min(above, key=lambda x: x.bottom) if above else None

    # ───────────────────────────────────────────────────────
    def _find_bullish_obs(self, df: pd.DataFrame, tf: str) -> List[OrderBlock]:
        obs = []
        n = len(df)
        look = min(self.lookback, n - 5)

        for i in range(n - look, n - 3):
            # کندل نزولی (یا کندل بیس)
            is_bear = df["close"].iloc[i] < df["open"].iloc[i]
            if not is_bear:
                continue

            body = abs(df["close"].iloc[i] - df["open"].iloc[i])
            rng  = df["high"].iloc[i] - df["low"].iloc[i]
            if rng == 0 or body / rng < self.min_body_ratio:
                continue

            # حرکت صعودی قوی بعد از آن
            move_ok = False
            for j in range(i + 1, min(i + 6, n)):
                move = (df["high"].iloc[j] - df["close"].iloc[i]) / (df["close"].iloc[i] + 1e-10)
                if move >= self.min_move_pct:
                    move_ok = True
                    break

            if not move_ok:
                continue

            # FVG همراه
            imb = self._check_imbalance(df, i, "bullish")

            # نقدینگی
            liq_above, liq_below = self._check_liquidity(df, i)

            strength = self._calc_ob_strength(df, i, "bullish")

            obs.append(OrderBlock(
                type=OBType.BULLISH,
                status=OBStatus.VALID,
                top=max(float(df["open"].iloc[i]), float(df["close"].iloc[i])),
                bottom=float(df["low"].iloc[i]),
                origin_candle=i,
                timestamp=int(df["timestamp"].iloc[i]),
                strength=strength,
                touches=0,
                volume=float(df["volume"].iloc[i]),
                imbalance=imb,
                liquidity_above=liq_above,
                liquidity_below=liq_below,
                timeframe=tf
            ))

        return obs

    def _find_bearish_obs(self, df: pd.DataFrame, tf: str) -> List[OrderBlock]:
        obs = []
        n   = len(df)
        look = min(self.lookback, n - 5)

        for i in range(n - look, n - 3):
            # کندل صعودی
            is_bull = df["close"].iloc[i] > df["open"].iloc[i]
            if not is_bull:
                continue

            body = abs(df["close"].iloc[i] - df["open"].iloc[i])
            rng  = df["high"].iloc[i] - df["low"].iloc[i]
            if rng == 0 or body / rng < self.min_body_ratio:
                continue

            # حرکت نزولی قوی بعد
            move_ok = False
            for j in range(i + 1, min(i + 6, n)):
                move = (df["open"].iloc[i] - df["low"].iloc[j]) / (df["open"].iloc[i] + 1e-10)
                if move >= self.min_move_pct:
                    move_ok = True
                    break

            if not move_ok:
                continue

            imb = self._check_imbalance(df, i, "bearish")
            liq_above, liq_below = self._check_liquidity(df, i)
            strength = self._calc_ob_strength(df, i, "bearish")

            obs.append(OrderBlock(
                type=OBType.BEARISH,
                status=OBStatus.VALID,
                top=float(df["high"].iloc[i]),
                bottom=min(float(df["open"].iloc[i]), float(df["close"].iloc[i])),
                origin_candle=i,
                timestamp=int(df["timestamp"].iloc[i]),
                strength=strength,
                touches=0,
                volume=float(df["volume"].iloc[i]),
                imbalance=imb,
                liquidity_above=liq_above,
                liquidity_below=liq_below,
                timeframe=tf
            ))

        return obs

    def _update_status(self, obs: List[OrderBlock], df: pd.DataFrame) -> List[OrderBlock]:
        """آپدیت وضعیت OB‌ها"""
        current = float(df["close"].iloc[-1])

        for ob in obs:
            future = df.iloc[ob.origin_candle + 1:]
            touch_count = 0

            for _, row in future.iterrows():
                low  = float(row["low"])
                high = float(row["high"])
                close = float(row["close"])

                if ob.type == OBType.BULLISH:
                    if low <= ob.top and high >= ob.bottom:
                        touch_count += 1
                        # شکست کامل
                        if close < ob.bottom:
                            ob.status = OBStatus.BROKEN
                            ob.type   = OBType.BREAKER  # تبدیل به Breaker
                            break
                        # میتیگیشن
                        elif low <= ob.mid:
                            ob.status = OBStatus.MITIGATED

                elif ob.type == OBType.BEARISH:
                    if high >= ob.bottom and low <= ob.top:
                        touch_count += 1
                        if close > ob.top:
                            ob.status = OBStatus.BROKEN
                            ob.type   = OBType.BREAKER
                            break
                        elif high >= ob.mid:
                            ob.status = OBStatus.MITIGATED

            ob.touches = touch_count

        return obs

    def _check_imbalance(self, df: pd.DataFrame, i: int, direction: str) -> bool:
        """چک FVG همراه با OB"""
        if i + 2 >= len(df) or i < 1:
            return False
        if direction == "bullish":
            return df["low"].iloc[i + 2] > df["high"].iloc[i - 1]
        else:
            return df["high"].iloc[i + 2] < df["low"].iloc[i - 1]

    def _check_liquidity(self, df: pd.DataFrame, i: int) -> Tuple[bool, bool]:
        """چک نقدینگی اطراف OB"""
        look = 20
        start = max(0, i - look)
        window = df.iloc[start:i]
        if window.empty:
            return False, False

        ob_high = float(df["high"].iloc[i])
        ob_low  = float(df["low"].iloc[i])
        tol     = ob_high * 0.001

        equal_highs = sum(1 for h in window["high"] if abs(float(h) - ob_high) < tol)
        equal_lows  = sum(1 for l in window["low"]  if abs(float(l) - ob_low)  < tol)

        return equal_highs >= 2, equal_lows >= 2

    def _calc_ob_strength(self, df: pd.DataFrame, i: int, direction: str) -> float:
        """قدرت OB"""
        vol_avg  = df["volume"].iloc[max(0, i-20):i].mean()
        vol_curr = float(df["volume"].iloc[i])
        vol_score = min(vol_curr / (vol_avg + 1e-10) / 3, 1.0)

        body  = abs(float(df["close"].iloc[i]) - float(df["open"].iloc[i]))
        rng   = float(df["high"].iloc[i]) - float(df["low"].iloc[i])
        body_score = body / (rng + 1e-10)

        # مومنتوم بعد از OB
        if i + 3 < len(df):
            if direction == "bullish":
                move = (float(df["high"].iloc[i:i+4].max()) - float(df["close"].iloc[i])) \
                       / (float(df["close"].iloc[i]) + 1e-10)
            else:
                move = (float(df["close"].iloc[i]) - float(df["low"].iloc[i:i+4].min())) \
                       / (float(df["close"].iloc[i]) + 1e-10)
            mom_score = min(move * 20, 1.0)
        else:
            mom_score = 0.5

        return round((vol_score * 0.3 + body_score * 0.3 + mom_score * 0.4) * 100, 1)

    def _filter_and_sort(self, obs: List[OrderBlock], df: pd.DataFrame) -> List[OrderBlock]:
        current = float(df["close"].iloc[-1])
        # فقط OB های valid یا mitigated نزدیک
        filtered = []
        for ob in obs:
            dist = abs(ob.mid - current) / (current + 1e-10)
            if ob.status == OBStatus.BROKEN and ob.type != OBType.BREAKER:
                continue
            if dist > 0.15:  # بیشتر از ۱۵٪ دور
                continue
            filtered.append(ob)

        return sorted(filtered, key=lambda x: x.strength, reverse=True)

