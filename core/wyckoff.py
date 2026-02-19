import numpy as np
import pandas as pd
from utils.logger import get_logger
from utils.helpers import calculate_atr


class WyckoffAnalyzer:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("Wyckoff")

    def detect_phase(self, df, lookback=50):
        if len(df) < lookback:
            return {'phase': 'unknown', 'confidence': 0, 'bias': 'neutral'}

        recent = df.tail(lookback)
        price_range = recent['high'].max() - recent['low'].min()
        avg_price = recent['close'].mean()

        if avg_price == 0:
            return {'phase': 'unknown', 'confidence': 0, 'bias': 'neutral'}

        range_pct = price_range / avg_price

        vol_q1 = recent['volume'].iloc[:lookback // 4].mean()
        vol_q2 = recent['volume'].iloc[lookback // 4:lookback // 2].mean()
        vol_q3 = recent['volume'].iloc[lookback // 2:3 * lookback // 4].mean()
        vol_q4 = recent['volume'].iloc[3 * lookback // 4:].mean()

        vol_trend_early = (vol_q2 - vol_q1) / (vol_q1 + 1e-10)
        vol_trend_late = (vol_q4 - vol_q3) / (vol_q3 + 1e-10)

        close_first = recent['close'].iloc[:lookback // 4].mean()
        close_mid = recent['close'].iloc[lookback // 4:3 * lookback // 4].mean()
        close_last = recent['close'].iloc[3 * lookback // 4:].mean()

        price_trend_early = (close_mid - close_first) / (close_first + 1e-10)
        price_trend_late = (close_last - close_mid) / (close_mid + 1e-10)

        atr = calculate_atr(df, 14)
        if len(atr) >= lookback:
            atr_first = atr.iloc[-lookback:-lookback // 2].mean()
            atr_last = atr.iloc[-lookback // 2:].mean()
            vol_contraction = atr_last / (atr_first + 1e-10) < 0.8
        else:
            vol_contraction = False

        if range_pct < 0.08 and abs(price_trend_early + price_trend_late) < 0.03:
            if vol_trend_late > 0.15 and price_trend_late > 0:
                phase = 'accumulation'
                confidence = min(0.5 + vol_trend_late * 0.3 + abs(price_trend_late) * 2, 0.95)
                bias = 'bullish'
            elif vol_trend_late > 0.15 and price_trend_late < 0:
                phase = 'distribution'
                confidence = min(0.5 + vol_trend_late * 0.3 + abs(price_trend_late) * 2, 0.95)
                bias = 'bearish'
            elif vol_contraction:
                phase = 'consolidation'
                confidence = 0.5
                bias = 'neutral'
            else:
                phase = 'ranging'
                confidence = 0.4
                bias = 'neutral'
        elif price_trend_late > 0.03 and vol_trend_late > 0:
            phase = 'markup'
            confidence = min(0.5 + price_trend_late * 5, 0.95)
            bias = 'bullish'
        elif price_trend_late < -0.03 and vol_trend_late > 0:
            phase = 'markdown'
            confidence = min(0.5 + abs(price_trend_late) * 5, 0.95)
            bias = 'bearish'
        elif price_trend_late > 0.03 and vol_trend_late < -0.1:
            phase = 'markup_weakening'
            confidence = 0.6
            bias = 'neutral'
        elif price_trend_late < -0.03 and vol_trend_late < -0.1:
            phase = 'markdown_weakening'
            confidence = 0.6
            bias = 'neutral'
        else:
            phase = 'transition'
            confidence = 0.35
            bias = 'neutral'

        return {
            'phase': phase,
            'confidence': confidence,
            'bias': bias,
            'price_trend_early': price_trend_early,
            'price_trend_late': price_trend_late,
            'vol_trend_early': vol_trend_early,
            'vol_trend_late': vol_trend_late,
            'range_pct': range_pct,
            'volatility_contracting': vol_contraction
        }

    def detect_spring(self, df, swing_lows, lookback=5):
        springs = []
        for sl in swing_lows:
            idx = sl['index']
            price = sl['price']
            for i in range(idx + 1, min(idx + lookback + 1, len(df))):
                if df['low'].iloc[i] < price and df['close'].iloc[i] > price:
                    depth = (price - df['low'].iloc[i]) / price
                    vol_avg = df['volume'].iloc[max(0, i - 10):i].mean()
                    vol_ratio = df['volume'].iloc[i] / (vol_avg + 1e-10)

                    springs.append({
                        'index': i,
                        'timestamp': df.index[i],
                        'spring_low': float(df['low'].iloc[i]),
                        'support_level': price,
                        'close': float(df['close'].iloc[i]),
                        'depth': depth,
                        'volume_ratio': vol_ratio,
                        'type': 'spring',
                        'direction': 'bullish',
                        'strength': min(depth * 50 + vol_ratio * 0.2, 1.0)
                    })
                    break
        return springs

    def detect_upthrust(self, df, swing_highs, lookback=5):
        upthrusts = []
        for sh in swing_highs:
            idx = sh['index']
            price = sh['price']
            for i in range(idx + 1, min(idx + lookback + 1, len(df))):
                if df['high'].iloc[i] > price and df['close'].iloc[i] < price:
                    depth = (df['high'].iloc[i] - price) / price
                    vol_avg = df['volume'].iloc[max(0, i - 10):i].mean()
                    vol_ratio = df['volume'].iloc[i] / (vol_avg + 1e-10)

                    upthrusts.append({
                        'index': i,
                        'timestamp': df.index[i],
                        'upthrust_high': float(df['high'].iloc[i]),
                        'resistance_level': price,
                        'close': float(df['close'].iloc[i]),
                        'depth': depth,
                        'volume_ratio': vol_ratio,
                        'type': 'upthrust',
                        'direction': 'bearish',
                        'strength': min(depth * 50 + vol_ratio * 0.2, 1.0)
                    })
                    break
        return upthrusts

    def analyze(self, df, swing_highs=None, swing_lows=None):
        phase = self.detect_phase(df)

        springs = []
        upthrusts = []
        if swing_lows:
            springs = self.detect_spring(df, swing_lows)
        if swing_highs:
            upthrusts = self.detect_upthrust(df, swing_highs)

        return {
            'phase': phase,
            'springs': springs,
            'upthrusts': upthrusts,
            'recent_spring': springs[-1] if springs else None,
            'recent_upthrust': upthrusts[-1] if upthrusts else None
        }
