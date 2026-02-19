"""
╔══════════════════════════════════════════════════════════════╗
║                  VOLUME PROFILE VISIBLE RANGE                ║
║   POC + VAH + VAL + Developing POC + Delta Profile           ║
╚══════════════════════════════════════════════════════════════╝
"""

import numpy as np
import pandas as pd
from typing import Dict, Tuple, Optional, List
from dataclasses import dataclass
from scipy.stats import gaussian_kde
from loguru import logger


@dataclass
class VolumeProfile:
    prices: np.ndarray
    volumes: np.ndarray
    total_volume: float
    poc_price: float
    poc_volume: float
    vah_price: float
    val_price: float
    value_area_volume: float
    value_area_percent: float
    developing_poc: float
    delta_profile: np.ndarray
    high_volume_nodes: List[float]
    low_volume_nodes: List[float]


class VolumeProfileCalculator:
    """
    محاسبه VPVR پیشرفته:
    - POC (Point of Control)
    - VAH/VAL (70% Value Area)
    - Developing POC
    - Delta Profile
    - High/Low Volume Nodes
    """

    def __init__(self, bins: int = 100, value_area_percent: float = 0.70):
        self.bins = bins
        self.value_area_percent = value_area_percent

    def calculate(self, df: pd.DataFrame, session: str = "24h") -> VolumeProfile:
        """
        session:
            "24h"      → کل روز
            "asian"    → 01:00-09:00 UTC
            "european" → 07:00-16:00 UTC
            "american" → 13:00-22:00 UTC
            "custom"   → از ستون session در دیتافریم
        """
        if df.empty:
            raise ValueError("DataFrame خالی")

        # فیلتر سشن
        data = self._filter_session(df, session)

        if data.empty:
            data = df.copy()

        high = data["high"].values.astype(float)
        low  = data["low"].values.astype(float)
        close = data["close"].values.astype(float)
        volume = data["volume"].values.astype(float)

        # قیمت‌های استفاده شده در هر کندل
        price_range = np.linspace(low.min(), high.max(), self.bins)
        volume_at_price = np.zeros(self.bins)

        # توزیع حجم در هر سطح قیمتی
        for i in range(len(data)):
            h = high[i]
            l = low[i]
            v = volume[i]

            # توزیع یکنواخت حجم بین low و high
            idx_low  = np.searchsorted(price_range, l, side='left')
            idx_high = np.searchsorted(price_range, h, side='right')
            indices  = slice(max(0, idx_low), min(self.bins, idx_high))

            if indices.stop > indices.start:
                vol_per_bin = v / (indices.stop - indices.start)
                volume_at_price[indices] += vol_per_bin

        total_volume = volume_at_price.sum()
        if total_volume == 0:
            raise ValueError("حجم کل صفر")

        # POC
        poc_idx = np.argmax(volume_at_price)
        poc_price = price_range[poc_idx]
        poc_volume = volume_at_price[poc_idx]

        # Value Area (70%)
        sorted_indices = np.argsort(volume_at_price)[::-1]
        cumulative = 0
        vah_idx = val_idx = poc_idx

        for idx in sorted_indices:
            cumulative += volume_at_price[idx]
            if volume_at_price[idx] > volume_at_price[vah_idx]:
                vah_idx = idx
            if volume_at_price[idx] < volume_at_price[val_idx]:
                val_idx = idx

            if cumulative >= total_volume * self.value_area_percent:
                break

        vah_price = price_range[vah_idx]
        val_price = price_range[val_idx]
        value_area_volume = cumulative

        # Developing POC (POC در حال شکل‌گیری - آخرین ۲۰٪ داده)
        recent_data = data.tail(int(len(data) * 0.2))
        if not recent_data.empty:
            dev_poc = self._calc_developing_poc(recent_data, price_range)
        else:
            dev_poc = poc_price

        # Delta Profile
        delta_profile = self._calc_delta_profile(data, price_range)

        # High / Low Volume Nodes
        hvn = self._find_hvn_lvn(volume_at_price, price_range, threshold=1.5)
        lvn = self._find_hvn_lvn(volume_at_price, price_range, threshold=0.5, high=False)

        return VolumeProfile(
            prices=price_range,
            volumes=volume_at_price,
            total_volume=total_volume,
            poc_price=poc_price,
            poc_volume=poc_volume,
            vah_price=vah_price,
            val_price=val_price,
            value_area_volume=value_area_volume,
            value_area_percent=round(value_area_volume / total_volume * 100, 2),
            developing_poc=dev_poc,
            delta_profile=delta_profile,
            high_volume_nodes=hvn,
            low_volume_nodes=lvn
        )

    def _filter_session(self, df: pd.DataFrame, session: str) -> pd.DataFrame:
        if session == "24h":
            return df.copy()

        df = df.copy()
        df["datetime"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        df["hour"] = df["datetime"].dt.hour

        if session == "asian":
            mask = df["hour"].between(1, 8)
        elif session == "european":
            mask = df["hour"].between(7, 15)
        elif session == "american":
            mask = df["hour"].between(13, 21)
        else:
            return df

        return df[mask]

    def _calc_developing_poc(self, df: pd.DataFrame, price_range: np.ndarray) -> float:
        high = df["high"].values.astype(float)
        low  = df["low"].values.astype(float)
        vol  = df["volume"].values.astype(float)

        vol_at_price = np.zeros(len(price_range))
        for i in range(len(df)):
            idx_l = np.searchsorted(price_range, low[i], side='left')
            idx_h = np.searchsorted(price_range, high[i], side='right')
            indices = slice(max(0, idx_l), min(len(price_range), idx_h))
            if indices.stop > indices.start:
                vol_per_bin = vol[i] / (indices.stop - indices.start)
                vol_at_price[indices] += vol_per_bin

        return price_range[np.argmax(vol_at_price)]

    def _calc_delta_profile(self, df: pd.DataFrame, price_range: np.ndarray) -> np.ndarray:
        """Delta = Buy Volume - Sell Volume (تقریبی)"""
        delta = np.zeros(len(price_range))
        close = df["close"].values.astype(float)
        open_ = df["open"].values.astype(float)
        high  = df["high"].values.astype(float)
        low   = df["low"].values.astype(float)
        vol   = df["volume"].values.astype(float)

        for i in range(len(df)):
            c = close[i]
            o = open_[i]
            h = high[i]
            l = low[i]
            v = vol[i]

            # تقریب: اگر close > open → خریدار غالب
            buy_vol  = v * (c - o) / (h - l + 1e-10) if c > o else 0
            sell_vol = v * (o - c) / (h - l + 1e-10) if o > c else 0

            idx_l = np.searchsorted(price_range, l, side='left')
            idx_h = np.searchsorted(price_range, h, side='right')
            indices = slice(max(0, idx_l), min(len(price_range), idx_h))

            if indices.stop > indices.start:
                bins = indices.stop - indices.start
                delta[indices] += (buy_vol - sell_vol) / bins

        return delta

    def _find_hvn_lvn(
        self,
        volume_at_price: np.ndarray,
        price_range: np.ndarray,
        threshold: float = 1.5,
        high: bool = True
    ) -> List[float]:
        avg_vol = volume_at_price.mean()
        target = volume_at_price > avg_vol * threshold if high else volume_at_price < avg_vol * threshold
        nodes = price_range[target]
        # گروه‌بندی نزدیک
        if len(nodes) == 0:
            return []
        grouped = []
        current = [nodes[0]]
        for i in range(1, len(nodes)):
            if abs(nodes[i] - current[-1]) < (price_range[1] - price_range[0]) * 5:
                current.append(nodes[i])
            else:
                grouped.append(np.mean(current))
                current = [nodes[i]]
        grouped.append(np.mean(current))
        return grouped

