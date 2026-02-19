import pandas as pd
import numpy as np
from utils.logger import get_logger


class Liquidity:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("Liquidity")
        self.lookback = config.get('smc', {}).get('liquidity_lookback', 50)

    def find_equal_highs(self, df, tolerance=0.001, min_touches=2):
        levels = []
        highs = df['high'].values

        for i in range(len(highs)):
            touches = 0
            touch_indices = [i]
            for j in range(i + 1, min(i + self.lookback, len(highs))):
                if abs(highs[j] - highs[i]) / highs[i] < tolerance:
                    touches += 1
                    touch_indices.append(j)

            if touches >= min_touches - 1:
                levels.append({
                    'price': highs[i],
                    'type': 'buy_side_liquidity',
                    'touches': touches + 1,
                    'indices': touch_indices,
                    'timestamp': df.index[i],
                    'strength': min((touches + 1) / 5.0, 1.0)
                })

        return self._remove_duplicate_levels(levels)

    def find_equal_lows(self, df, tolerance=0.001, min_touches=2):
        levels = []
        lows = df['low'].values

        for i in range(len(lows)):
            touches = 0
            touch_indices = [i]
            for j in range(i + 1, min(i + self.lookback, len(lows))):
                if abs(lows[j] - lows[i]) / lows[i] < tolerance:
                    touches += 1
                    touch_indices.append(j)

            if touches >= min_touches - 1:
                levels.append({
                    'price': lows[i],
                    'type': 'sell_side_liquidity',
                    'touches': touches + 1,
                    'indices': touch_indices,
                    'timestamp': df.index[i],
                    'strength': min((touches + 1) / 5.0, 1.0)
                })

        return self._remove_duplicate_levels(levels)

    def find_liquidity_voids(self, df, min_gap_pct=0.005):
        voids = []
        for i in range(1, len(df)):
            gap_up = df['low'].iloc[i] - df['high'].iloc[i - 1]
            gap_down = df['low'].iloc[i - 1] - df['high'].iloc[i]
            price = df['close'].iloc[i]

            if gap_up / price > min_gap_pct:
                voids.append({
                    'high': df['low'].iloc[i],
                    'low': df['high'].iloc[i - 1],
                    'index': i,
                    'timestamp': df.index[i],
                    'type': 'bullish_void',
                    'size': gap_up / price,
                    'filled': False
                })
            elif gap_down / price > min_gap_pct:
                voids.append({
                    'high': df['low'].iloc[i - 1],
                    'low': df['high'].iloc[i],
                    'index': i,
                    'timestamp': df.index[i],
                    'type': 'bearish_void',
                    'size': gap_down / price,
                    'filled': False
                })

        return voids

    def _remove_duplicate_levels(self, levels, tolerance=0.002):
        if not levels:
            return levels
        levels.sort(key=lambda x: x['price'])
        unique = [levels[0]]
        for level in levels[1:]:
            if abs(level['price'] - unique[-1]['price']) / unique[-1]['price'] > tolerance:
                unique.append(level)
            else:
                if level['touches'] > unique[-1]['touches']:
                    unique[-1] = level
        return unique

    def get_nearest_liquidity(self, current_price, levels, direction='both'):
        above = [l for l in levels if l['price'] > current_price]
        below = [l for l in levels if l['price'] < current_price]

        nearest = {}
        if above and direction in ('both', 'above'):
            nearest['above'] = min(above, key=lambda x: x['price'] - current_price)
        if below and direction in ('both', 'below'):
            nearest['below'] = max(below, key=lambda x: current_price - x['price'])

        return nearest

    def analyze(self, df):
        buy_side = self.find_equal_highs(df)
        sell_side = self.find_equal_lows(df)
        voids = self.find_liquidity_voids(df)

        return {
            'buy_side': buy_side,
            'sell_side': sell_side,
            'voids': voids,
            'all_levels': buy_side + sell_side
        }
