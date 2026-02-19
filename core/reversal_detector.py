"""
🔥 Reversal Detector - Advanced Warning System
تشخیص زودهنگام چرخش روند با:
1. تماس با خط روند/زون
2. تایم زون فعال
3. فشردگی قیمت (Compression)
4. واگرایی + حجم (Divergence)
"""
import numpy as np
import pandas as pd
from utils.logger import get_logger
from utils.helpers import calculate_rsi, calculate_atr

class ReversalDetector:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("Reversal")

    def scan(self, df, df_4h, symbol):
        """
        اسکن برای سیگنال چرخش (CHoCH Warning)
        """
        if df.empty or len(df) < 50:
            return None

        current_price = df['close'].iloc[-1]
        
        # 1. بررسی تماس با سطح کلیدی (HTF Zone)
        zone_hit = self._check_zone_interaction(df_4h, current_price)
        if not zone_hit:
            return None # اگر به سطح نخورده، خارج شو

        # 2. بررسی تایم زون
        session = self._get_session(df.index[-1])
        if session not in ['london', 'newyork']:
            return None # خارج از سشن ترید نمیکیم

        # 3. بررسی فشردگی (Compression)
        is_compressed = self._check_compression(df)
        
        # 4. بررسی واگرایی + حجم
        divergence = self._check_divergence(df)

        # === نتیجه‌گیری ===
        if divergence['has_divergence'] and divergence['volume_spike']:
            # 🚨 سیگنال چرخش قطعی
            signal_type = "🚨 REVERSAL ALERT (CHoCH SETUP)"
            confidence = 0.9
        elif is_compressed and zone_hit:
            # ⚠️ هشدار آمادگی (فشردگی)
            signal_type = "⚠️ COMPRESSION ALERT (Breakout Soon)"
            confidence = 0.7
        else:
            return None

        return {
            'symbol': symbol,
            'price': current_price,
            'zone': zone_hit,
            'session': session,
            'compression': is_compressed,
            'divergence': divergence,
            'signal_type': signal_type,
            'confidence': confidence,
            'direction': 'bullish' if zone_hit['type'] == 'demand' else 'bearish'
        }

    def _check_zone_interaction(self, df_4h, price):
        """آیا قیمت به زون 4H خورده؟"""
        if df_4h.empty: return None
        
        # پیدا کردن آخرین سویینگ‌های اصلی
        highs = df_4h['high'].tail(20)
        lows = df_4h['low'].tail(20)
        
        # تعریف ساده زون: آخرین سویینگ‌های مهم
        supply_zone = {'price': highs.max(), 'type': 'supply'}
        demand_zone = {'price': lows.min(), 'type': 'demand'}
        
        # فاصله با قیمت
        dist_supply = abs(price - supply_zone['price']) / price
        dist_demand = abs(price - demand_zone['price']) / price
        
        tolerance = 0.005 # 0.5 درصد تحمل
        
        if dist_demand < tolerance:
            return demand_zone
        if dist_supply < tolerance:
            return supply_zone
            
        return None

    def _get_session(self, timestamp):
        hour = timestamp.hour
        if 8 <= hour < 16: return 'london'
        if 13 <= hour < 21: return 'newyork'
        return 'off'

    def _check_compression(self, df):
        """بررسی فشردگی (BB Squeeze یا ATR Drop)"""
        # ATR Drop: اگر ATR نسبت به میانگین ۲۰ روزه ۵۰٪ کمتر شده باشه
        atr = calculate_atr(df, 14)
        if atr.empty: return False
        
        current_atr = atr.iloc[-1]
        avg_atr = atr.rolling(20).mean().iloc[-1]
        
        if current_atr < (avg_atr * 0.7): # کمتر از ۷۰٪ میانگین
            return True
        return False

    def _check_divergence(self, df):
        """بررسی واگرایی معمولی + حجم"""
        # RSI
        rsi = calculate_rsi(df['close'], 14)
        if rsi.empty: return {'has_divergence': False}
        
        # قیمت ۵ کندل اخیر
        price_curr = df['close'].iloc[-1]
        price_prev = df['close'].iloc[-5]
        
        # RSI ۵ کندل اخیر
        rsi_curr = rsi.iloc[-1]
        rsi_prev = rsi.iloc[-5]
        
        has_div = False
        div_type = None
        
        # واگرایی صعودی: قیمت پایینتر، RSI بالاتر
        if price_curr < price_prev and rsi_curr > rsi_prev:
            has_div = True
            div_type = 'bullish'
            
        # واگرایی نزولی: قیمت بالاتر، RSI پایینتر
        elif price_curr > price_prev and rsi_curr < rsi_prev:
            has_div = True
            div_type = 'bearish'
            
        # چک کردن حجم (Volume Spike)
        vol = df['volume'].iloc[-1]
        avg_vol = df['volume'].rolling(20).mean().iloc[-1]
        vol_spike = vol > (avg_vol * 1.5)
        
        return {
            'has_divergence': has_div,
            'type': div_type,
            'volume_spike': vol_spike,
            'rsi_value': rsi_curr
        }
