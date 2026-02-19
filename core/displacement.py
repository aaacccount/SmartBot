import numpy as np
import pandas as pd
from utils.logger import get_logger
from utils.helpers import calculate_atr


class Displacement:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("Displacement")

    def detect(self, df, atr_multiplier=2.0, volume_multiplier=1.5):
        displacements = []
        if len(df) < 25:
            return displacements

        atr = calculate_atr(df, 14)
        vol_avg = df['volume'].rolling(20).mean()

        for i in range(20, len(df)):
            body_size = abs(df['close'].iloc[i] - df['open'].iloc[i])
            candle_range = df['high'].iloc[i] - df['low'].iloc[i]

            if candle_range == 0:
                continue

            body_ratio = body_size / candle_range
            atr_val = atr.iloc[i]
            vol_avg_val = vol_avg.iloc[i]

            if atr_val == 0 or vol_avg_val == 0 or np.isnan(atr_val) or np.isnan(vol_avg_val):
                continue

            is_large = body_size > atr_val * atr_multiplier
            is_high_vol = df['volume'].iloc[i] > vol_avg_val * volume_multiplier
            is_strong = body_ratio > 0.65

            if is_large and is_high_vol and is_strong:
                direction = 'bullish' if df['close'].iloc[i] > df['open'].iloc[i] else 'bearish'

                continuation = 0
                for j in range(1, min(4, len(df) - i)):
                    next_idx = i + j
                    if direction == 'bullish' and df['close'].iloc[next_idx] > df['close'].iloc[next_idx - 1]:
                        continuation += 1
                    elif direction == 'bearish' and df['close'].iloc[next_idx] < df['close'].iloc[next_idx - 1]:
                        continuation += 1

                prev_bodies = []
                for j in range(max(0, i - 5), i):
                    prev_bodies.append(abs(df['close'].iloc[j] - df['open'].iloc[j]))
                avg_prev_body = np.mean(prev_bodies) if prev_bodies else body_size
                relative_size = body_size / (avg_prev_body + 1e-10)

                strength = min(
                    (body_size / atr_val) * 0.25 +
                    (df['volume'].iloc[i] / vol_avg_val) * 0.25 +
                    body_ratio * 0.2 +
                    (continuation / 3) * 0.15 +
                    min(relative_size / 5, 1.0) * 0.15,
                    1.0
                )

                displacements.append({
                    'index': i,
                    'timestamp': df.index[i],
                    'direction': direction,
                    'open': float(df['open'].iloc[i]),
                    'close': float(df['close'].iloc[i]),
                    'high': float(df['high'].iloc[i]),
                    'low': float(df['low'].iloc[i]),
                    'body_size': body_size,
                    'atr_multiple': body_size / atr_val,
                    'volume_multiple': df['volume'].iloc[i] / vol_avg_val,
                    'body_ratio': body_ratio,
                    'continuation': continuation,
                    'relative_size': relative_size,
                    'strength': strength,
                    'creates_fvg': self._check_fvg_creation(df, i, direction)
                })

        return displacements

    def _check_fvg_creation(self, df, index, direction):
        if index < 1 or index >= len(df) - 1:
            return False

        if direction == 'bullish':
            return df['low'].iloc[index + 1] > df['high'].iloc[index - 1]
        else:
            return df['high'].iloc[index + 1] < df['low'].iloc[index - 1]

    def get_recent_displacement(self, df, lookback=10):
        disps = self.detect(df)
        recent = [d for d in disps if d['index'] >= len(df) - lookback]
        if recent:
            return max(recent, key=lambda x: x['strength'])
        return None

    def analyze(self, df):
        displacements = self.detect(df)
        recent = [d for d in displacements if d['index'] >= len(df) - 20]

        bullish_disps = [d for d in recent if d['direction'] == 'bullish']
        bearish_disps = [d for d in recent if d['direction'] == 'bearish']

        return {
            'all': displacements,
            'recent': recent,
            'bullish': bullish_disps,
            'bearish': bearish_disps,
            'last': recent[-1] if recent else None,
            'has_recent': len(recent) > 0,
            'dominant_direction': 'bullish' if len(bullish_disps) > len(bearish_disps)
                                 else 'bearish' if len(bearish_disps) > len(bullish_disps)
                                 else 'neutral'
        }
