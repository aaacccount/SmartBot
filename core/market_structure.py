import pandas as pd
import numpy as np
from utils.logger import get_logger


class MarketStructure:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("MarketStructure")
        self.swing_lookback = config.get('smc', {}).get('swing_lookback', 10)

    def find_swing_highs(self, df, lookback=None):
        if lookback is None:
            lookback = self.swing_lookback
        highs = []
        high_vals = df['high'].values
        for i in range(lookback, len(df) - lookback):
            if high_vals[i] == max(high_vals[i - lookback:i + lookback + 1]):
                highs.append({
                    'index': i,
                    'timestamp': df.index[i],
                    'price': high_vals[i],
                    'type': 'swing_high'
                })
        return highs

    def find_swing_lows(self, df, lookback=None):
        if lookback is None:
            lookback = self.swing_lookback
        lows = []
        low_vals = df['low'].values
        for i in range(lookback, len(df) - lookback):
            if low_vals[i] == min(low_vals[i - lookback:i + lookback + 1]):
                lows.append({
                    'index': i,
                    'timestamp': df.index[i],
                    'price': low_vals[i],
                    'type': 'swing_low'
                })
        return lows

    def find_swing_points(self, df, lookback=None):
        highs = self.find_swing_highs(df, lookback)
        lows = self.find_swing_lows(df, lookback)
        points = highs + lows
        points.sort(key=lambda x: x['index'])
        return points

    def detect_bos(self, df, swing_points):
        bos_signals = []
        highs = [p for p in swing_points if p['type'] == 'swing_high']
        lows = [p for p in swing_points if p['type'] == 'swing_low']

        for i in range(1, len(highs)):
            prev_high = highs[i - 1]
            curr_idx = highs[i]['index']
            for j in range(prev_high['index'] + 1, min(curr_idx + 1, len(df))):
                if df['close'].iloc[j] > prev_high['price']:
                    bos_signals.append({
                        'index': j,
                        'timestamp': df.index[j],
                        'price': df['close'].iloc[j],
                        'broken_level': prev_high['price'],
                        'direction': 'bullish',
                        'type': 'bos'
                    })
                    break

        for i in range(1, len(lows)):
            prev_low = lows[i - 1]
            curr_idx = lows[i]['index']
            for j in range(prev_low['index'] + 1, min(curr_idx + 1, len(df))):
                if df['close'].iloc[j] < prev_low['price']:
                    bos_signals.append({
                        'index': j,
                        'timestamp': df.index[j],
                        'price': df['close'].iloc[j],
                        'broken_level': prev_low['price'],
                        'direction': 'bearish',
                        'type': 'bos'
                    })
                    break

        bos_signals.sort(key=lambda x: x['index'])
        return bos_signals

    def detect_choch(self, df, swing_points):
        choch_signals = []
        if len(swing_points) < 4:
            return choch_signals

        for i in range(3, len(swing_points)):
            pts = swing_points[i - 3:i + 1]

            if (pts[0]['type'] == 'swing_high' and pts[2]['type'] == 'swing_high' and
                    pts[1]['type'] == 'swing_low' and pts[3]['type'] == 'swing_low'):
                if pts[2]['price'] < pts[0]['price'] and pts[3]['price'] < pts[1]['price']:
                    close_vals = df['close'].iloc[pts[2]['index']:].values
                    for j, c in enumerate(close_vals):
                        if c > pts[2]['price']:
                            actual_idx = pts[2]['index'] + j
                            if actual_idx < len(df):
                                choch_signals.append({
                                    'index': actual_idx,
                                    'timestamp': df.index[actual_idx],
                                    'price': c,
                                    'broken_level': pts[2]['price'],
                                    'direction': 'bullish',
                                    'type': 'choch'
                                })
                            break

            if (pts[0]['type'] == 'swing_low' and pts[2]['type'] == 'swing_low' and
                    pts[1]['type'] == 'swing_high' and pts[3]['type'] == 'swing_high'):
                if pts[2]['price'] > pts[0]['price'] and pts[3]['price'] > pts[1]['price']:
                    close_vals = df['close'].iloc[pts[2]['index']:].values
                    for j, c in enumerate(close_vals):
                        if c < pts[2]['price']:
                            actual_idx = pts[2]['index'] + j
                            if actual_idx < len(df):
                                choch_signals.append({
                                    'index': actual_idx,
                                    'timestamp': df.index[actual_idx],
                                    'price': c,
                                    'broken_level': pts[2]['price'],
                                    'direction': 'bearish',
                                    'type': 'choch'
                                })
                            break

        choch_signals.sort(key=lambda x: x['index'])
        return choch_signals

    def get_trend(self, df, swing_points):
        if len(swing_points) < 4:
            return 'neutral'

        recent = swing_points[-4:]
        highs = [p for p in recent if p['type'] == 'swing_high']
        lows = [p for p in recent if p['type'] == 'swing_low']

        if len(highs) >= 2 and len(lows) >= 2:
            if highs[-1]['price'] > highs[-2]['price'] and lows[-1]['price'] > lows[-2]['price']:
                return 'bullish'
            elif highs[-1]['price'] < highs[-2]['price'] and lows[-1]['price'] < lows[-2]['price']:
                return 'bearish'

        return 'neutral'

    def analyze(self, df):
        swing_points = self.find_swing_points(df)
        bos = self.detect_bos(df, swing_points)
        choch = self.detect_choch(df, swing_points)
        trend = self.get_trend(df, swing_points)

        return {
            'swing_points': swing_points,
            'bos': bos,
            'choch': choch,
            'trend': trend,
            'swing_highs': [p for p in swing_points if p['type'] == 'swing_high'],
            'swing_lows': [p for p in swing_points if p['type'] == 'swing_low']
        }
