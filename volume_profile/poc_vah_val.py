"""
╔══════════════════════════════════════════════════════════════╗
║                POC / VAH / VAL DYNAMIC TRACKING              ║
║   Real-time + Session-based + Confluence Zones               ║
╚══════════════════════════════════════════════════════════════╝
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from dataclasses import dataclass
from collections import deque
import time

from volume_profile.vpvr import VolumeProfileCalculator, VolumeProfile


@dataclass
class POCLevel:
    price: float
    strength: float          # 0-100
    age_minutes: int
    session: str
    is_developing: bool = False
    confluence_with_ob: bool = False
    confluence_with_fvg: bool = False


class POCTracker:
    """
    ردیابی زنده POC / VAH / VAL در چندین سشن
    """

    def __init__(self):
        self.calculator = VolumeProfileCalculator(bins=120)
        self.poc_history: Dict[str, deque] = {
            "24h": deque(maxlen=50),
            "asian": deque(maxlen=30),
            "european": deque(maxlen=30),
            "american": deque(maxlen=30),
        }
        self.current_profiles: Dict[str, VolumeProfile] = {}
        self.last_calc: Dict[str, float] = {}

    def update(self, df: pd.DataFrame, symbol: str = "BTCUSDT"):
        """آپدیت زنده - هر کندل جدید"""
        now = time.time()

        for session in ["24h", "asian", "european", "american"]:
            if now - self.last_calc.get(session, 0) < 60:  # هر ۶۰ ثانیه
                continue

            try:
                profile = self.calculator.calculate(df, session=session)
                self.current_profiles[session] = profile

                poc_level = POCLevel(
                    price=profile.poc_price,
                    strength=round(profile.poc_volume / profile.total_volume * 1000, 1),
                    age_minutes=0,
                    session=session,
                    is_developing=abs(profile.poc_price - profile.developing_poc) < (df["close"].iloc[-1] * 0.001),
                    confluence_with_ob=False,  # بعداً از smart_money پر میشه
                    confluence_with_fvg=False
                )

                self.poc_history[session].append(poc_level)
                self.last_calc[session] = now

            except Exception as e:
                logger.warning(f"POC update {session} error: {e}")

    def get_strongest_poc(self, min_strength: float = 15.0) -> Optional[POCLevel]:
        candidates = []
        for session, history in self.poc_history.items():
            if history:
                latest = history[-1]
                if latest.strength >= min_strength:
                    candidates.append(latest)

        if not candidates:
            return None

        # قوی‌ترین + نزدیک‌ترین به قیمت فعلی
        current_price = list(self.current_profiles.values())[0].poc_price if self.current_profiles else 0
        scored = [(p, p.strength / (1 + abs(p.price - current_price) / current_price * 100)) for p in candidates]
        return max(scored, key=lambda x: x[1])[0]

    def get_value_area(self, session: str = "24h") -> Optional[Tuple[float, float]]:
        profile = self.current_profiles.get(session)
        if profile:
            return profile.val_price, profile.vah_price
        return None

    def is_price_in_value_area(self, price: float, session: str = "24h") -> bool:
        area = self.get_value_area(session)
        if area:
            val, vah = area
            return val <= price <= vah
        return False

    def get_hvn_lvn_zones(self) -> Dict[str, List[float]]:
        zones = {"hvn": [], "lvn": []}
        for profile in self.current_profiles.values():
            zones["hvn"].extend(profile.high_volume_nodes)
            zones["lvn"].extend(profile.low_volume_nodes)
        return zones

