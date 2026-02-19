# config/settings.py

from dataclasses import dataclass, field
from typing import List, Dict
from enum import Enum
import os
from dotenv import load_dotenv

load_dotenv()

class TradingMode(Enum):
    LIVE = "live"
    PAPER = "paper"
    BACKTEST = "backtest"

class TimeFrame(Enum):
    M1 = "1m"
    M5 = "5m"
    M15 = "15m"
    M30 = "30m"
    H1 = "1h"
    H4 = "4h"
    D1 = "1d"
    W1 = "1w"

@dataclass
class TradingSession:
    """تنظیمات سشن‌های معاملاتی"""
    name: str
    start_hour: int
    end_hour: int
    utc_offset: int = 0
    
SESSIONS = {
    "london": TradingSession("London", 8, 17, 0),
    "new_york": TradingSession("New York", 13, 22, 0),
    "london_ny_overlap": TradingSession("London-NY Overlap", 13, 17, 0),
    "asian": TradingSession("Asian", 0, 9, 0)
}

@dataclass
class RiskSettings:
    """تنظیمات مدیریت ریسک"""
    max_risk_per_trade: float = 1.0  # درصد
    max_daily_risk: float = 3.0
    max_drawdown: float = 10.0
    risk_reward_min: float = 2.0
    max_concurrent_trades: int = 3
    use_trailing_stop: bool = True
    trailing_stop_percent: float = 0.5

@dataclass
class TPSettings:
    """تنظیمات Take Profit چند سطحی"""
    tp1_percent: float = 0.3  # 30% پوزیشن
    tp1_rr: float = 1.0  # نسبت ریسک به ریوارد
    tp2_percent: float = 0.4  # 40% پوزیشن
    tp2_rr: float = 2.0
    tp3_percent: float = 0.3  # 30% پوزیشن
    tp3_rr: float = 3.0

@dataclass
class SmartMoneySettings:
    """تنظیمات استراتژی Smart Money"""
    # Order Block
    ob_lookback: int = 50
    ob_strength_min: float = 0.7
    ob_max_age_candles: int = 100
    
    # Liquidity
    liquidity_lookback: int = 100
    liquidity_threshold: float = 0.8
    
    # FVG
    fvg_min_gap_percent: float = 0.1
    fvg_max_age: int = 50
    
    # BOS/ChoCH
    structure_lookback: int = 50
    swing_strength: int = 3
    
    # Stop Hunt
    stop_hunt_threshold: float = 0.3
    stop_hunt_lookback: int = 20

@dataclass
class MultiTimeframeSettings:
    """تنظیمات مولتی تایم فریم"""
    trend_timeframe: TimeFrame = TimeFrame.H4
    structure_timeframe: TimeFrame = TimeFrame.H1
    entry_timeframe: TimeFrame = TimeFrame.M15
    precision_timeframe: TimeFrame = TimeFrame.M5
    
    # وزن‌دهی تایم فریم‌ها
    weights: Dict[str, float] = field(default_factory=lambda: {
        "H4": 0.4,
        "H1": 0.3,
        "M15": 0.2,
        "M5": 0.1
    })

@dataclass
class BacktestSettings:
    """تنظیمات بک‌تست"""
    start_date: str = "2024-01-01"
    end_date: str = "2024-12-01"
    initial_capital: float = 10000.0
    commission: float = 0.1  # درصد
    slippage: float = 0.05  # درصد
    use_spread: bool = True

@dataclass
class Settings:
    """تنظیمات اصلی"""
    # حالت معامله
    trading_mode: TradingMode = TradingMode.PAPER
    
    # ارزها
    trading_pairs: List[str] = field(default_factory=lambda: [
        "BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT", "XRP/USDT"
    ])
    
    # تنظیمات زیرمجموعه
    risk: RiskSettings = field(default_factory=RiskSettings)
    tp: TPSettings = field(default_factory=TPSettings)
    smart_money: SmartMoneySettings = field(default_factory=SmartMoneySettings)
    mtf: MultiTimeframeSettings = field(default_factory=MultiTimeframeSettings)
    backtest: BacktestSettings = field(default_factory=BacktestSettings)
    
    # Database
    db_url: str = "sqlite:///smart_money_trader.db"
    
    # Logging
    log_level: str = "INFO"
    log_file: str = "logs/trading.log"

# نمونه گلوبال
settings = Settings()
