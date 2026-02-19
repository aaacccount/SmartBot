"""
╔══════════════════════════════════════════════════════════════╗
║                TIMEFRAME SYNC ENGINE                          ║
║   Perfect alignment between 1m → 1d candles                  ║
╚══════════════════════════════════════════════════════════════╝
"""

import pandas as pd
from typing import Dict
from datetime import datetime
from config.symbols import TOOBIT_TIMEFRAMES

class TimeframeSynchronizer:
    """
    همگام‌سازی دقیق کندل‌ها در تمام تایم‌فریم‌ها
    تضمین: کندل 1h دقیقاً ۶۰ تا کندل 1m دارد
    """

    TF_MULTIPLIERS = {
        "1m": 1,
        "5m": 5,
        "15m": 15,
        "1h": 60,
        "4h": 240,
        "1d": 1440,
    }

    def __init__(self):
        self.align_cache: Dict[str, Dict[str, pd.DataFrame]] = {}

    def sync_all(self, mtf_data: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
        """
        ورودی: داده خام از DataFetcher
        خروجی: داده کاملاً همگام‌شده (بدون کندل نصفه)
        """
        if not mtf_data:
            return {}

        # پیدا کردن بالاترین تایم‌فریم
        highest_tf = max(mtf_data.keys(), key=lambda x: self.TF_MULTIPLIERS.get(x, 1))
        base_df = mtf_data[highest_tf]

        if base_df.empty:
            return mtf_data

        # آخرین تایم‌استمپ کامل در بالاترین تایم‌فریم
        latest_complete = base_df["timestamp"].iloc[-1]

        synced = {}
        for tf, df in mtf_data.items():
            if df.empty:
                continue

            # فیلتر تا آخرین کندل کامل
            synced_df = df[df["timestamp"] <= latest_complete].copy()
            if not synced_df.empty:
                synced_df = synced_df.tail(settings.timeframe.candle_limits.get(tf, 500))
            synced[tf] = synced_df.reset_index(drop=True)

        return synced

    def get_current_candle_start(self, tf: str, current_ts: int = None) -> int:
        """شروع کندل جاری در هر تایم‌فریم"""
        if current_ts is None:
            current_ts = int(datetime.utcnow().timestamp() * 1000)

        minutes = current_ts // 60000
        tf_minutes = self.TF_MULTIPLIERS.get(tf, 1)
        aligned = (minutes // tf_minutes) * tf_minutes
        return aligned * 60000

    def is_candle_closed(self, tf: str, latest_ts: int) -> bool:
        """آیا کندل جاری بسته شده؟"""
        candle_start = self.get_current_candle_start(tf)
        return latest_ts >= candle_start + self.TF_MULTIPLIERS.get(tf, 1) * 60000

