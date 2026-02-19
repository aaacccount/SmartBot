import pandas as pd
import numpy as np
from utils.logger import get_logger


class FairValueGap:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("FVG")
        self.min_size = config.get('smc', {}).get('fvg_min_size', 0.001)

    def find_bullish_fvg(self, df):
        fvgs = []
        for i in range(2, len(df)):
            gap_low = df['high'].iloc[i - 2]
            gap_high = df['low'].iloc[i]
            mid_candle_high = df['high'].iloc[i - 1]
            mid_candle_low = df['low'].iloc[i - 1]
            price = df['close'].iloc[i]

            if gap_high > gap_low:
                gap_size = (gap_high - gap_low) / price
                if gap_size >= self.min_size:
                    fvgs.append({
                        'index': i - 1,
                        'timestamp': df.index[i - 1],
                        'high': gap_high,
                        'low': gap_low,
                        'mid': (gap_high + gap_low) / 2,
                        'size': gap_size,
                        'type': 'bullish_fvg',
                        'filled': False,
                        'fill_pct': 0.0
                    })

        return fvgs

    def find_bearish_fvg(self, df):
        fvgs = []
        for i in range(2, len(df)):
            gap_high = df['low'].iloc[i - 2]
            gap_low = df['high'].iloc[i]
            price = df['close'].iloc[i]

            if gap_high > gap_low:
                gap_size = (gap_high - gap_low) / price
                if gap_size >= self.min_size:
                    fvgs.append({
                        'index': i - 1,
                        'timestamp': df.index[i - 1],
                        'high': gap_high,
                        'low': gap_low,
                        'mid': (gap_high + gap_low) / 2,
                        'size': gap_size,
                        'type': 'bearish_fvg',
                        'filled': False,
                        'fill_pct': 0.0
                    })

        return fvgs

    def update_fvg_status(self, fvgs, current_price):
        active = []
        for fvg in fvgs:
            if fvg['type'] == 'bullish_fvg':
                if current_price <= fvg['low']:
                    fvg['filled'] = True
                    fvg['fill_pct'] = 1.0
                elif current_price < fvg['high']:
                    fvg['fill_pct'] = (fvg['high'] - current_price) / (fvg['high'] - fvg['low'])
            elif fvg['type'] == 'bearish_fvg':
                if current_price >= fvg['high']:
                    fvg['filled'] = True
                    fvg['fill_pct'] = 1.0
                elif current_price > fvg['low']:
                    fvg['fill_pct'] = (current_price - fvg['low']) / (fvg['high'] - fvg['low'])

            if not fvg['filled']:
                active.append(fvg)

        return active

    def find_all(self, df):
        bullish = self.find_bullish_fvg(df)
        bearish = self.find_bearish_fvg(df)

        return {
            'bullish': bullish,
            'bearish': bearish,
            'all': bullish + bearish
        }
