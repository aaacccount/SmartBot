"""
تنظیمات نمادهای معاملاتی
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional


@dataclass
class SymbolConfig:
    """تنظیمات یک نماد"""
    symbol: str
    base: str
    quote: str
    category: str           # spot / futures / perp
    min_qty: float = 0.001
    tick_size: float = 0.01
    custom_leverage: Optional[int] = None
    active: bool = True
    priority: int = 1       # ۱=بالا ۲=متوسط ۳=پایین


# ─── نمادهای پیش‌فرض ──────────────────────────────────────
DEFAULT_SYMBOLS: List[SymbolConfig] = [
    # ─── Major Crypto ──────────────────────────────────────
    SymbolConfig("BTCUSDT",  "BTC", "USDT", "perp", 0.001, 0.1,  priority=1),
    SymbolConfig("ETHUSDT",  "ETH", "USDT", "perp", 0.01,  0.01, priority=1),
    SymbolConfig("SOLUSDT",  "SOL", "USDT", "perp", 0.1,   0.01, priority=1),
    SymbolConfig("BNBUSDT",  "BNB", "USDT", "perp", 0.01,  0.01, priority=1),
    SymbolConfig("XRPUSDT",  "XRP", "USDT", "perp", 1.0,   0.001,priority=2),
    SymbolConfig("ADAUSDT",  "ADA", "USDT", "perp", 10.0,  0.0001,priority=2),
    SymbolConfig("DOGEUSDT", "DOGE","USDT", "perp", 100.0, 0.00001,priority=2),
    SymbolConfig("AVAXUSDT", "AVAX","USDT", "perp", 0.1,   0.01, priority=2),
    SymbolConfig("DOTUSDT",  "DOT", "USDT", "perp", 1.0,   0.001,priority=3),
    SymbolConfig("LINKUSDT", "LINK","USDT", "perp", 1.0,   0.001,priority=3),
]

# ─── تایم‌فریم‌ها به فرمت Toobit ──────────────────────────
TOOBIT_TIMEFRAMES: Dict[str, str] = {
    "1m":  "1",
    "5m":  "5",
    "15m": "15",
    "30m": "30",
    "1h":  "60",
    "4h":  "240",
    "1d":  "D",
    "1w":  "W",
}

# ─── سشن‌های معاملاتی ─────────────────────────────────────
TRADING_SESSIONS = {
    "asian":    {"start": "01:00", "end": "09:00", "tz": "UTC"},
    "european": {"start": "07:00", "end": "16:00", "tz": "UTC"},
    "american": {"start": "13:00", "end": "22:00", "tz": "UTC"},
    "crypto":   {"start": "00:00", "end": "23:59", "tz": "UTC"},
}

def get_active_symbols() -> List[str]:
    """لیست نمادهای فعال"""
    return [s.symbol for s in DEFAULT_SYMBOLS if s.active]

def get_symbol_config(symbol: str) -> Optional[SymbolConfig]:
    """دریافت تنظیمات یک نماد"""
    for s in DEFAULT_SYMBOLS:
        if s.symbol == symbol:
            return s
    return None

