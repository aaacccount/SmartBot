import numpy as np
from utils.logger import get_logger


class Inducement:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("Inducement")

    def detect(self, df, swing_points):
        inducements = []
        if len(swing_points) < 3 or len(df) < 10:
            return inducements

        for i in range(2, len(swing_points)):
            prev = swing_points[i - 2]
            mid = swing_points[i - 1]
            current = swing_points[i]

            if prev['type'] == 'swing_high' and current['type'] == 'swing_high':
                if current['price'] > prev['price']:
                    minor_lows = self._find_minor_points(
                        df, prev['index'], current['index'], 'low'
                    )
                    for ml in minor_lows:
                        for k in range(ml['index'] + 1, min(current['index'] + 5, len(df))):
                            if df['low'].iloc[k] < ml['price']:
                                if df['close'].iloc[k] > ml['price']:
                                    inducements.append({
                                        'index': k,
                                        'timestamp': df.index[k],
                                        'inducement_level': ml['price'],
                                        'sweep_price': float(df['low'].iloc[k]),
                                        'close_price': float(df['close'].iloc[k]),
                                        'type': 'bullish_inducement',
                                        'direction': 'bullish',
                                        'context': 'higher_high_formation'
                                    })
                                break

            elif prev['type'] == 'swing_low' and current['type'] == 'swing_low':
                if current['price'] < prev['price']:
                    minor_highs = self._find_minor_points(
                        df, prev['index'], current['index'], 'high'
                    )
                    for mh in minor_highs:
                        for k in range(mh['index'] + 1, min(current['index'] + 5, len(df))):
                            if df['high'].iloc[k] > mh['price']:
                                if df['close'].iloc[k] < mh['price']:
                                    inducements.append({
                                        'index': k,
                                        'timestamp': df.index[k],
                                        'inducement_level': mh['price'],
                                        'sweep_price': float(df['high'].iloc[k]),
                                        'close_price': float(df['close'].iloc[k]),
                                        'type': 'bearish_inducement',
                                        'direction': 'bearish',
                                        'context': 'lower_low_formation'
                                    })
                                break

        return inducements

    def _find_minor_points(self, df, start_idx, end_idx, point_type, lookback=3):
        points = []
        for i in range(start_idx + lookback, end_idx - lookback):
            if i < lookback or i >= len(df) - lookback:
                continue

            if point_type == 'low':
                window = df['low'].iloc[i - lookback:i + lookback + 1]
                if df['low'].iloc[i] == window.min():
                    points.append({
                        'index': i,
                        'price': float(df['low'].iloc[i])
                    })
            elif point_type == 'high':
                window = df['high'].iloc[i - lookback:i + lookback + 1]
                if df['high'].iloc[i] == window.max():
                    points.append({
                        'index': i,
                        'price': float(df['high'].iloc[i])
                    })

        return points

    def analyze(self, df, swing_points):
        inducements = self.detect(df, swing_points)
        recent = [ind for ind in inducements if ind['index'] >= len(df) - 30]

        return {
            'all': inducements,
            'recent': recent,
            'bullish': [i for i in recent if i['direction'] == 'bullish'],
            'bearish': [i for i in recent if i['direction'] == 'bearish'],
            'has_recent': len(recent) > 0,
            'last': recent[-1] if recent else None
        }
