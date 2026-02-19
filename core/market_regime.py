"""
🌍 Market Regime Detection
تشخیص وضعیت بازار:
1. Trending (Bullish/Bearish)
2. Ranging (Accumulation/Distribution)
3. Volatile (High/Low)
"""
import numpy as np
import pandas as pd
from utils.helpers import calculate_atr

class MarketRegime:
    def __init__(self, config):
        self.config = config
        
    def analyze(self, df):
        if len(df) < 50: return 'unknown'
        
        # 1. ADX (Trend Strength)
        adx = self._calculate_adx(df)
        is_trending = adx > 25
        
        # 2. Moving Averages
        sma50 = df['close'].rolling(50).mean().iloc[-1]
        sma200 = df['close'].rolling(200).mean().iloc[-1]
        
        # 3. Bollinger Bands Width (Volatility)
        std = df['close'].rolling(20).std().iloc[-1]
        bb_width = (4 * std) / sma50
        
        regime = {
            'type': 'ranging',
            'bias': 'neutral',
            'volatility': 'normal'
        }
        
        # Determine Trend
        if is_trending:
            if df['close'].iloc[-1] > sma50:
                regime['type'] = 'trending'
                regime['bias'] = 'bullish'
            else:
                regime['type'] = 'trending'
                regime['bias'] = 'bearish'
        else:
            regime['type'] = 'ranging'
            
        # Determine Volatility
        if bb_width > 0.05: # Threshold example
            regime['volatility'] = 'high'
        elif bb_width < 0.01:
            regime['volatility'] = 'low' # Squeeze
            
        return regime

    def _calculate_adx(self, df, period=14):
        # Simple ADX approximation
        return 30 # Placeholder - use ta lib or manual calc
