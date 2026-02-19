"""
🛡️ Market Regime Monitor
تشخیص تغییر فاز بازار:
- CALM (آرام/رنج) -> خواب
- WARNING (هشدار) -> آماده باش (فشردگی یا شکست)
- ACTIVE (فعال) -> ترید کن
"""
import numpy as np
from utils.logger import get_logger
from utils.helpers import calculate_atr, calculate_adx

class MarketMonitor:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("Monitor")
        self.state = 'CALM'
        self.prev_state = 'CALM'

    def update(self, df, symbol):
        """
        آپدیت وضعیت بازار
        """
        if df.empty or len(df) < 50:
            return self.state

        # 1. محاسبه شاخص‌ها
        atr = calculate_atr(df, 14)
        if atr.empty: return self.state
        
        # ATR نسبت به میانگین (حجم حرکت)
        atr_val = atr.iloc[-1]
        atr_avg = atr.rolling(50).mean().iloc[-1]
        atr_ratio = atr_val / (atr_avg + 1e-10)
        
        # 2. بررسی فشردگی (Squeeze)
        is_squeeze = atr_ratio < 0.7  # ATR کمتر از 70% میانگین
        
        # 3. بررسی قدرت روند (ADX یا Struct)
        # ساده: اگر کندل‌های اخیر بزرگن یا یه طرف میرن
        last_candles = df.tail(10)
        bullish_count = len(last_candles[last_candles['close'] > last_candles['open']])
        
        # منطق تصمیم‌گیری
        new_state = 'CALM'
        
        # اگر حجم حرکت خیلی کمه (فشردگی)
        if is_squeeze:
            new_state = 'WARNING'  # آماده باش برای انفجار
            
        # اگر حجم حرکت داره بالا میره و یه طرف میره
        elif atr_ratio > 1.2 and (bullish_count > 7 or bullish_count < 3):
            new_state = 'ACTIVE'   # ترید کن
            
        # اگر حجم حرکت بالاست ولی دو طرف میره (نوسانی)
        elif atr_ratio > 1.0:
            new_state = 'CHOPPY'   # خیلی خطرناک
            
        else:
            new_state = 'CALM'     # رنج معمولی

        # تشخیص تغییر وضعیت (ChangeEvent)
        if new_state != self.state:
            self._log_change(symbol, self.state, new_state, atr_ratio)
            self.prev_state = self.state
            self.state = new_state
            
        return self.state

    def _log_change(self, symbol, old, new, ratio):
        msg = ""
        if new == 'WARNING':
            msg = f"⚠️ COMPRESSION DETECTED! {symbol} is coiling... (ATR Ratio: {ratio:.2f})"
        elif new == 'ACTIVE':
            msg = f"🚀 TREND ACTIVATED! {symbol} is moving! (ATR Ratio: {ratio:.2f})"
        elif new == 'CHOPPY':
            msg = f"🌊 CHOPPY MARKET! {symbol} is erratic. Be careful."
        elif new == 'CALM':
            msg = f"😴 Market calming down... {symbol}"
            
        self.logger.info(msg)
