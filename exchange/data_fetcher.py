"""
╔══════════════════════════════════════════════════════════════╗
║         DATA FETCHER - دریافت و کش داده                     ║
║   Multi-TF + Cache + Retry + Historical Download            ║
╚══════════════════════════════════════════════════════════════╝
"""

import pandas as pd
import numpy as np
import sqlite3
import time
import json
import os
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from pathlib import Path
from loguru import logger
from threading import Lock

from exchange.toobit_client import ToobitClient, Kline, get_client
from config.settings import settings
from config.symbols import TOOBIT_TIMEFRAMES


# ═══════════════════════════════════════════════════════════
#   CACHE MANAGER
# ═══════════════════════════════════════════════════════════

class CacheManager:
    """مدیریت کش داده‌های کندل"""

    def __init__(self, db_path: str = None):
        self.db_path = db_path or str(settings.data_dir / "cache.db")
        self._lock = Lock()
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS klines (
                    symbol TEXT,
                    timeframe TEXT,
                    timestamp INTEGER,
                    open REAL,
                    high REAL,
                    low REAL,
                    close REAL,
                    volume REAL,
                    PRIMARY KEY (symbol, timeframe, timestamp)
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_klines
                ON klines (symbol, timeframe, timestamp)
            """)
            conn.commit()

    def save_klines(self, symbol: str, timeframe: str, df: pd.DataFrame):
        """ذخیره کندل‌ها در کش"""
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                records = []
                for _, row in df.iterrows():
                    records.append((
                        symbol, timeframe,
                        int(row["timestamp"]),
                        float(row["open"]),
                        float(row["high"]),
                        float(row["low"]),
                        float(row["close"]),
                        float(row["volume"])
                    ))
                conn.executemany("""
                    INSERT OR REPLACE INTO klines
                    (symbol, timeframe, timestamp, open, high, low, close, volume)
                    VALUES (?,?,?,?,?,?,?,?)
                """, records)
                conn.commit()

    def load_klines(
        self,
        symbol: str,
        timeframe: str,
        limit: int = 500,
        start_time: int = None
    ) -> Optional[pd.DataFrame]:
        """بارگذاری کندل‌ها از کش"""
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                query = """
                    SELECT timestamp, open, high, low, close, volume
                    FROM klines
                    WHERE symbol=? AND timeframe=?
                """
                params = [symbol, timeframe]

                if start_time:
                    query += " AND timestamp >= ?"
                    params.append(start_time)

                query += " ORDER BY timestamp DESC LIMIT ?"
                params.append(limit)

                df = pd.read_sql_query(query, conn, params=params)
                if df.empty:
                    return None

                df = df.sort_values("timestamp").reset_index(drop=True)
                df["datetime"] = pd.to_datetime(df["timestamp"], unit="ms")
                return df

    def get_last_timestamp(self, symbol: str, timeframe: str) -> Optional[int]:
        """آخرین تایم‌استمپ ذخیره شده"""
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                cur = conn.execute("""
                    SELECT MAX(timestamp) FROM klines
                    WHERE symbol=? AND timeframe=?
                """, (symbol, timeframe))
                result = cur.fetchone()
                return result[0] if result and result[0] else None

    def clear_old_data(self, days: int = 365):
        """پاک کردن داده‌های قدیمی"""
        cutoff = int((time.time() - days * 86400) * 1000)
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM klines WHERE timestamp < ?", (cutoff,))
                conn.commit()


# ═══════════════════════════════════════════════════════════
#   DATA FETCHER
# ═══════════════════════════════════════════════════════════

class DataFetcher:
    """
    دریافت داده از Toobit با:
    - کش هوشمند
    - دانلود تاریخی
    - مولتی تایم‌فریم
    - به‌روزرسانی خودکار
    - محاسبه اندیکاتورها
    """

    # تبدیل تایم‌فریم به ثانیه
    TF_SECONDS = {
        "1m":  60,
        "5m":  300,
        "15m": 900,
        "30m": 1800,
        "1h":  3600,
        "4h":  14400,
        "1d":  86400,
        "1w":  604800,
    }

    def __init__(self, client: ToobitClient = None):
        self.client = client or get_client()
        self.cache = CacheManager()
        self._live_data: Dict[str, Dict[str, pd.DataFrame]] = {}
        self._lock = Lock()

    # ═══════════════════════════════════════════════════════
    #   MAIN FETCH
    # ═══════════════════════════════════════════════════════

    def get_klines(
        self,
        symbol: str,
        timeframe: str,
        limit: int = 500,
        use_cache: bool = True,
        add_indicators: bool = True
    ) -> pd.DataFrame:
        """
        دریافت کندل‌ها با کش هوشمند
        timeframe: "1m", "5m", "15m", "1h", "4h", "1d"
        """

        toobit_tf = TOOBIT_TIMEFRAMES.get(timeframe, timeframe)

        # ─── چک کش ───────────────────────────────────────
        if use_cache:
            cached = self.cache.load_klines(symbol, timeframe, limit)
            if cached is not None and len(cached) >= limit * 0.9:
                # بررسی تازگی داده
                last_ts = cached["timestamp"].iloc[-1]
                tf_sec = self.TF_SECONDS.get(timeframe, 60)
                if time.time() * 1000 - last_ts < tf_sec * 2000:
                    if add_indicators:
                        return self._add_indicators(cached)
                    return cached

        # ─── دریافت از API ────────────────────────────────
        logger.info(f"📥 دریافت {limit} کندل {symbol} {timeframe}")

        klines = self._fetch_with_retry(symbol, toobit_tf, limit)
        if not klines:
            # برگشت از کش حتی اگر قدیمی باشه
            cached = self.cache.load_klines(symbol, timeframe, limit)
            if cached is not None:
                logger.warning(f"⚠️ از کش قدیمی استفاده می‌شود: {symbol} {timeframe}")
                return cached
            return pd.DataFrame()

        # ─── تبدیل به DataFrame ───────────────────────────
        df = self._klines_to_df(klines)

        # ─── ذخیره در کش ─────────────────────────────────
        if use_cache and not df.empty:
            self.cache.save_klines(symbol, timeframe, df)

        if add_indicators:
            return self._add_indicators(df)
        return df

    def get_multi_timeframe(
        self,
        symbol: str,
        timeframes: List[str] = None,
        limits: Dict[str, int] = None,
        add_indicators: bool = True
    ) -> Dict[str, pd.DataFrame]:
        """
        دریافت داده برای همه تایم‌فریم‌ها
        Returns: {"1d": df, "4h": df, "1h": df, ...}
        """
        if timeframes is None:
            timeframes = settings.timeframe.timeframes

        if limits is None:
            limits = settings.timeframe.candle_limits

        result = {}
        for tf in timeframes:
            limit = limits.get(tf, 500)
            try:
                df = self.get_klines(
                    symbol, tf, limit,
                    add_indicators=add_indicators
                )
                if not df.empty:
                    result[tf] = df
                    logger.debug(f"✅ {symbol} {tf}: {len(df)} کندل")
                else:
                    logger.warning(f"⚠️ {symbol} {tf}: داده خالی")
            except Exception as e:
                logger.error(f"❌ {symbol} {tf}: {e}")

        return result

    def get_all_symbols_mtf(
        self,
        symbols: List[str],
        timeframes: List[str] = None
    ) -> Dict[str, Dict[str, pd.DataFrame]]:
        """دریافت داده همه نمادها در همه تایم‌فریم‌ها"""
        all_data = {}
        for symbol in symbols:
            logger.info(f"📊 دریافت داده {symbol}...")
            all_data[symbol] = self.get_multi_timeframe(symbol, timeframes)
        return all_data

    # ═══════════════════════════════════════════════════════
    #   HISTORICAL DOWNLOAD
    # ═══════════════════════════════════════════════════════

    def download_historical(
        self,
        symbol: str,
        timeframe: str,
        days: int = 365
    ) -> pd.DataFrame:
        """دانلود داده تاریخی کامل"""

        logger.info(f"📚 دانلود تاریخی {symbol} {timeframe} ({days} روز)")

        toobit_tf = TOOBIT_TIMEFRAMES.get(timeframe, timeframe)
        tf_sec = self.TF_SECONDS.get(timeframe, 3600)

        end_time = int(time.time() * 1000)
        start_time = int((time.time() - days * 86400) * 1000)

        all_klines = []
        current_end = end_time
        batch_size = 500

        while current_end > start_time:
            current_start = max(
                start_time,
                current_end - batch_size * tf_sec * 1000
            )

            klines = self._fetch_with_retry(
                symbol, toobit_tf, batch_size,
                start_time=current_start,
                end_time=current_end
            )

            if not klines:
                break

            all_klines.extend(klines)
            current_end = klines[0].timestamp - 1

            logger.debug(f"  {len(all_klines)} کندل دریافت شد...")
            time.sleep(0.3)  # rate limit

            if current_end <= start_time:
                break

        if not all_klines:
            return pd.DataFrame()

        # حذف تکراری‌ها
        seen = set()
        unique_klines = []
        for k in all_klines:
            if k.timestamp not in seen:
                seen.add(k.timestamp)
                unique_klines.append(k)

        df = self._klines_to_df(sorted(unique_klines, key=lambda x: x.timestamp))

        # ذخیره
        self.cache.save_klines(symbol, timeframe, df)
        logger.success(f"✅ {len(df)} کندل {symbol} {timeframe} ذخیره شد")

        return self._add_indicators(df)

    # ═══════════════════════════════════════════════════════
    #   LIVE DATA
    # ═══════════════════════════════════════════════════════

    def update_live_kline(self, symbol: str, timeframe: str, kline: Kline):
        """به‌روزرسانی آخرین کندل با داده لایو"""
        with self._lock:
            if symbol not in self._live_data:
                self._live_data[symbol] = {}

            if timeframe not in self._live_data[symbol]:
                df = self.get_klines(symbol, timeframe)
                self._live_data[symbol][timeframe] = df

            df = self._live_data[symbol][timeframe]
            if df.empty:
                return

            last_ts = df["timestamp"].iloc[-1]
            new_row = {
                "timestamp": kline.timestamp,
                "open": kline.open,
                "high": kline.high,
                "low": kline.low,
                "close": kline.close,
                "volume": kline.volume,
                "datetime": pd.to_datetime(kline.timestamp, unit="ms")
            }

            if kline.timestamp == last_ts:
                # آپدیت کندل فعلی
                for col, val in new_row.items():
                    df.iloc[-1, df.columns.get_loc(col)] = val
            elif kline.timestamp > last_ts:
                # کندل جدید
                new_df = pd.DataFrame([new_row])
                df = pd.concat([df, new_df], ignore_index=True)
                # نگه داشتن آخرین N کندل
                df = df.tail(1000).reset_index(drop=True)

            self._live_data[symbol][timeframe] = self._add_indicators(df)

    def get_live_data(
        self, symbol: str, timeframe: str
    ) -> Optional[pd.DataFrame]:
        """دریافت داده لایو"""
        with self._lock:
            return self._live_data.get(symbol, {}).get(timeframe)

    # ═══════════════════════════════════════════════════════
    #   MARKET INFO
    # ═══════════════════════════════════════════════════════

    def get_current_price(self, symbol: str) -> float:
        """قیمت فعلی"""
        try:
            ticker = self.client.rest.get_ticker(symbol)
            return float(ticker.get("lastPrice", 0))
        except:
            return 0.0

    def get_market_summary(self, symbol: str) -> dict:
        """خلاصه وضعیت بازار"""
        try:
            ticker = self.client.rest.get_ticker(symbol)
            funding = self.client.rest.get_funding_rate(symbol)
            oi = self.client.rest.get_open_interest(symbol)

            return {
                "symbol": symbol,
                "price": float(ticker.get("lastPrice", 0)),
                "change_24h": float(ticker.get("priceChangePercent", 0)),
                "volume_24h": float(ticker.get("volume", 0)),
                "high_24h": float(ticker.get("highPrice", 0)),
                "low_24h": float(ticker.get("lowPrice", 0)),
                "funding_rate": float(funding.get("fundingRate", 0)),
                "open_interest": float(oi.get("openInterest", 0)),
                "timestamp": int(time.time() * 1000)
            }
        except Exception as e:
            logger.error(f"get_market_summary {symbol}: {e}")
            return {}

    # ═══════════════════════════════════════════════════════
    #   HELPERS
    # ═══════════════════════════════════════════════════════

    def _fetch_with_retry(
        self,
        symbol: str,
        interval: str,
        limit: int,
        start_time: int = None,
        end_time: int = None,
        retries: int = 3
    ) -> list:
        """دریافت با retry خودکار"""
        for attempt in range(retries):
            try:
                klines = self.client.rest.get_klines(
                    symbol, interval, limit,
                    start_time=start_time,
                    end_time=end_time
                )
                return klines
            except Exception as e:
                if attempt < retries - 1:
                    wait = 2 ** attempt
                    logger.warning(f"⚠️ retry {attempt+1}/{retries} - انتظار {wait}s: {e}")
                    time.sleep(wait)
                else:
                    logger.error(f"❌ fetch failed after {retries} tries: {e}")
        return []

    def _klines_to_df(self, klines: list) -> pd.DataFrame:
        """تبدیل لیست Kline به DataFrame"""
        if not klines:
            return pd.DataFrame()

        data = [{
            "timestamp": k.timestamp,
            "open": k.open,
            "high": k.high,
            "low": k.low,
            "close": k.close,
            "volume": k.volume,
        } for k in klines]

        df = pd.DataFrame(data)
        df = df.drop_duplicates(subset=["timestamp"]).sort_values("timestamp")
        df = df.reset_index(drop=True)
        df["datetime"] = pd.to_datetime(df["timestamp"], unit="ms")
        return df

    def _add_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        اضافه کردن اندیکاتورهای پایه به DataFrame
        این داده‌ها توسط ماژول‌های دیگر استفاده می‌شوند
        """
        if df.empty or len(df) < 20:
            return df

        df = df.copy()
        c = df["close"]
        h = df["high"]
        l = df["low"]
        v = df["volume"]

        try:
            # ─── EMA ──────────────────────────────────────
            df["ema8"]   = c.ewm(span=8,   adjust=False).mean()
            df["ema21"]  = c.ewm(span=21,  adjust=False).mean()
            df["ema50"]  = c.ewm(span=50,  adjust=False).mean()
            df["ema200"] = c.ewm(span=200, adjust=False).mean()

            # ─── SMA ──────────────────────────────────────
            df["sma20"] = c.rolling(20).mean()
            df["sma50"] = c.rolling(50).mean()

            # ─── RSI ──────────────────────────────────────
            delta = c.diff()
            gain = delta.clip(lower=0).rolling(14).mean()
            loss = (-delta.clip(upper=0)).rolling(14).mean()
            rs = gain / (loss + 1e-10)
            df["rsi"] = 100 - (100 / (1 + rs))

            # ─── MACD ─────────────────────────────────────
            ema12 = c.ewm(span=12, adjust=False).mean()
            ema26 = c.ewm(span=26, adjust=False).mean()
            df["macd"]        = ema12 - ema26
            df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
            df["macd_hist"]   = df["macd"] - df["macd_signal"]

            # ─── Bollinger Bands ──────────────────────────
            bb_mid = c.rolling(20).mean()
            bb_std = c.rolling(20).std()
            df["bb_upper"] = bb_mid + 2 * bb_std
            df["bb_mid"]   = bb_mid
            df["bb_lower"] = bb_mid - 2 * bb_std
            df["bb_width"] = (df["bb_upper"] - df["bb_lower"]) / bb_mid
            df["bb_pct"]   = (c - df["bb_lower"]) / (df["bb_upper"] - df["bb_lower"] + 1e-10)

            # ─── ATR ──────────────────────────────────────
            tr = pd.concat([
                h - l,
                (h - c.shift()).abs(),
                (l - c.shift()).abs()
            ], axis=1).max(axis=1)
            df["atr"] = tr.rolling(14).mean()
            df["atr_pct"] = df["atr"] / c * 100

            # ─── Volume ───────────────────────────────────
            df["vol_sma20"]  = v.rolling(20).mean()
            df["vol_ratio"]  = v / (df["vol_sma20"] + 1e-10)
            df["vol_delta"]  = v * np.sign(c - df["open"])

            # ─── Stochastic ───────────────────────────────
            stoch_k = 14
            lowest_l = l.rolling(stoch_k).min()
            highest_h = h.rolling(stoch_k).max()
            df["stoch_k"] = 100 * (c - lowest_l) / (highest_h - lowest_l + 1e-10)
            df["stoch_d"] = df["stoch_k"].rolling(3).mean()

            # ─── ADX ──────────────────────────────────────
            df["adx"] = self._calc_adx(df)

            # ─── Candle Features ──────────────────────────
            df["body"]      = (c - df["open"]).abs()
            df["body_pct"]  = df["body"] / (h - l + 1e-10)
            df["upper_wick"] = h - pd.concat([c, df["open"]], axis=1).max(axis=1)
            df["lower_wick"] = pd.concat([c, df["open"]], axis=1).min(axis=1) - l
            df["is_bullish"] = (c > df["open"]).astype(int)
            df["is_bearish"] = (c < df["open"]).astype(int)
            df["change_pct"] = c.pct_change() * 100

        except Exception as e:
            logger.error(f"_add_indicators خطا: {e}")

        return df

    def _calc_adx(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """محاسبه ADX"""
        try:
            h = df["high"]
            l = df["low"]
            c = df["close"]

            tr = pd.concat([
                h - l,
                (h - c.shift()).abs(),
                (l - c.shift()).abs()
            ], axis=1).max(axis=1)

            dm_plus = np.where(
                (h.diff() > l.diff().abs()) & (h.diff() > 0),
                h.diff(), 0
            )
            dm_minus = np.where(
                (l.diff().abs() > h.diff()) & (l.diff() < 0),
                l.diff().abs(), 0
            )

            atr = tr.rolling(period).sum()
            di_plus  = 100 * pd.Series(dm_plus).rolling(period).sum() / (atr + 1e-10)
            di_minus = 100 * pd.Series(dm_minus).rolling(period).sum() / (atr + 1e-10)
            dx = 100 * (di_plus - di_minus).abs() / (di_plus + di_minus + 1e-10)
            adx = dx.rolling(period).mean()
            return adx
        except:
            return pd.Series(index=df.index, dtype=float)


# ═══════════════════════════════════════════════════════════
#   SINGLETON
# ═══════════════════════════════════════════════════════════

_fetcher_instance: Optional[DataFetcher] = None

def get_fetcher() -> DataFetcher:
    global _fetcher_instance
    if _fetcher_instance is None:
        _fetcher_instance = DataFetcher()
    return _fetcher_instance

