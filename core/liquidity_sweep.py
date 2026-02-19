"""
🎯 Liquidity Sweep & Stop Hunt - Professional Edition

Detection Types:
1. Swing Point Stop Hunt
2. Equal Highs/Lows Sweep  
3. Session High/Low Sweep
4. Cluster Stop Hunt (multi-level)
5. Turtle Soup Pattern (Linda Bradford)
6. Judas Swing (ICT)
7. Smart Money Trap
8. Stop Hunt + Displacement Combo
"""
import numpy as np
import pandas as pd
from datetime import time as dtime
from utils.logger import get_logger
from utils.helpers import calculate_atr


class LiquiditySweep:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("StopHunt")
        self.threshold = config.get('smc', {}).get('sweep_threshold', 0.002)
        self.min_rejection = config.get('smc', {}).get('min_rejection_ratio', 0.3)

    # ============================================
    # 1. Swing Point Stop Hunt
    # ============================================

    def detect_swing_stop_hunt(self, df, swing_points, lookback=10):
        """شناسایی استاپ هانت روی سویینگ‌های اصلی"""
        hunts = []
        if not swing_points or len(df) < 10:
            return hunts

        atr = calculate_atr(df, 14)

        for point in swing_points:
            idx = point['index']
            price = point['price']

            if idx >= len(df) - 1:
                continue

            for i in range(idx + 1, min(idx + lookback + 1, len(df))):
                atr_val = atr.iloc[i] if i < len(atr) and not np.isnan(atr.iloc[i]) else 0
                if atr_val == 0:
                    continue

                if point['type'] == 'swing_low':
                    penetration = price - df['low'].iloc[i]

                    if penetration > 0 and penetration / price > self.threshold * 0.3:
                        # تایید: قیمت باید برگرده بالای سطح
                        close_above = df['close'].iloc[i] > price
                        # wick analysis
                        lower_wick = min(df['open'].iloc[i], df['close'].iloc[i]) - df['low'].iloc[i]
                        body = abs(df['close'].iloc[i] - df['open'].iloc[i])
                        candle_range = df['high'].iloc[i] - df['low'].iloc[i]

                        rejection = lower_wick / (candle_range + 1e-10)

                        if close_above and rejection >= self.min_rejection:
                            # Confirmation candle check
                            has_confirmation = False
                            conf_strength = 0
                            if i + 1 < len(df):
                                next_close = df['close'].iloc[i + 1]
                                next_open = df['open'].iloc[i + 1]
                                if next_close > next_open and next_close > df['close'].iloc[i]:
                                    has_confirmation = True
                                    conf_strength = (next_close - next_open) / (atr_val + 1e-10)

                            # Volume spike check
                            vol_avg = df['volume'].iloc[max(0, i - 20):i].mean() if i > 20 else df['volume'].iloc[:i].mean()
                            vol_spike = df['volume'].iloc[i] / (vol_avg + 1e-10)

                            # Displacement after hunt
                            displacement = False
                            if i + 2 < len(df):
                                move_after = df['close'].iloc[i + 2] - df['low'].iloc[i]
                                if move_after > atr_val * 1.5:
                                    displacement = True

                            strength = self._calc_strength(
                                penetration / price, rejection, vol_spike,
                                has_confirmation, conf_strength, displacement
                            )

                            hunts.append({
                                'index': i,
                                'timestamp': df.index[i],
                                'hunt_price': float(df['low'].iloc[i]),
                                'recovery_price': float(df['close'].iloc[i]),
                                'original_level': price,
                                'type': 'bear_trap',
                                'direction': 'bullish',
                                'depth': float(penetration / price),
                                'depth_atr': float(penetration / atr_val),
                                'rejection_ratio': float(rejection),
                                'volume_spike': float(vol_spike),
                                'has_confirmation': has_confirmation,
                                'has_displacement': displacement,
                                'strength': strength,
                                'grade': self._grade(strength),
                                'entry_zone': {
                                    'high': float(price),
                                    'low': float(df['low'].iloc[i]),
                                    'optimal': float(price - (price - df['low'].iloc[i]) * 0.618)
                                }
                            })
                            break

                elif point['type'] == 'swing_high':
                    penetration = df['high'].iloc[i] - price

                    if penetration > 0 and penetration / price > self.threshold * 0.3:
                        close_below = df['close'].iloc[i] < price
                        upper_wick = df['high'].iloc[i] - max(df['open'].iloc[i], df['close'].iloc[i])
                        body = abs(df['close'].iloc[i] - df['open'].iloc[i])
                        candle_range = df['high'].iloc[i] - df['low'].iloc[i]

                        rejection = upper_wick / (candle_range + 1e-10)

                        if close_below and rejection >= self.min_rejection:
                            has_confirmation = False
                            conf_strength = 0
                            if i + 1 < len(df):
                                next_close = df['close'].iloc[i + 1]
                                next_open = df['open'].iloc[i + 1]
                                if next_close < next_open and next_close < df['close'].iloc[i]:
                                    has_confirmation = True
                                    conf_strength = (next_open - next_close) / (atr_val + 1e-10)

                            vol_avg = df['volume'].iloc[max(0, i - 20):i].mean() if i > 20 else df['volume'].iloc[:i].mean()
                            vol_spike = df['volume'].iloc[i] / (vol_avg + 1e-10)

                            displacement = False
                            if i + 2 < len(df):
                                move_after = df['high'].iloc[i] - df['close'].iloc[i + 2]
                                if move_after > atr_val * 1.5:
                                    displacement = True

                            strength = self._calc_strength(
                                penetration / price, rejection, vol_spike,
                                has_confirmation, conf_strength, displacement
                            )

                            hunts.append({
                                'index': i,
                                'timestamp': df.index[i],
                                'hunt_price': float(df['high'].iloc[i]),
                                'recovery_price': float(df['close'].iloc[i]),
                                'original_level': price,
                                'type': 'bull_trap',
                                'direction': 'bearish',
                                'depth': float(penetration / price),
                                'depth_atr': float(penetration / atr_val),
                                'rejection_ratio': float(rejection),
                                'volume_spike': float(vol_spike),
                                'has_confirmation': has_confirmation,
                                'has_displacement': displacement,
                                'strength': strength,
                                'grade': self._grade(strength),
                                'entry_zone': {
                                    'high': float(df['high'].iloc[i]),
                                    'low': float(price),
                                    'optimal': float(price + (df['high'].iloc[i] - price) * 0.618)
                                }
                            })
                            break

        return hunts

    # ============================================
    # 2. Equal Highs/Lows Sweep
    # ============================================

    def detect_equal_level_sweep(self, df, equal_levels, lookback=5):
        """سوئیپ سطوح equal high/low (لیکوئیدیتی تمیز)"""
        sweeps = []
        if not equal_levels or df.empty:
            return sweeps

        atr = calculate_atr(df, 14)

        for level in equal_levels:
            level_price = level['price']
            touches = level.get('touches', 2)

            for i in range(max(1, lookback), len(df)):
                atr_val = atr.iloc[i] if i < len(atr) and not np.isnan(atr.iloc[i]) else 0

                if level['type'] == 'buy_side_liquidity':
                    # بالای equal highs رفته و برگشته
                    was_below = all(df['high'].iloc[max(0, i - lookback):i] <= level_price * 1.001)
                    swept = df['high'].iloc[i] > level_price
                    rejected = df['close'].iloc[i] < level_price

                    if was_below and swept and rejected:
                        sweep_depth = (df['high'].iloc[i] - level_price) / (level_price + 1e-10)
                        wick = df['high'].iloc[i] - max(df['open'].iloc[i], df['close'].iloc[i])
                        rng = df['high'].iloc[i] - df['low'].iloc[i]
                        rejection_ratio = wick / (rng + 1e-10)

                        vol_avg = df['volume'].iloc[max(0, i - 20):i].mean()
                        vol_spike = df['volume'].iloc[i] / (vol_avg + 1e-10)

                        # بیشتر touch = لیکوئیدیتی بیشتر = سوئیپ قوی‌تر
                        liquidity_quality = min(touches / 5, 1.0)

                        strength = min(
                            rejection_ratio * 0.25 +
                            vol_spike * 0.1 +
                            liquidity_quality * 0.35 +
                            min(sweep_depth * 100, 1) * 0.15 +
                            (0.15 if df['close'].iloc[i] < df['open'].iloc[i] else 0),
                            1.0
                        )

                        sweeps.append({
                            'index': i,
                            'timestamp': df.index[i],
                            'level_price': level_price,
                            'sweep_price': float(df['high'].iloc[i]),
                            'close_price': float(df['close'].iloc[i]),
                            'type': 'equal_high_sweep',
                            'direction': 'bearish',
                            'touches': touches,
                            'sweep_depth': float(sweep_depth),
                            'rejection_ratio': float(rejection_ratio),
                            'volume_spike': float(vol_spike),
                            'liquidity_quality': float(liquidity_quality),
                            'strength': float(strength),
                            'grade': self._grade(strength)
                        })

                elif level['type'] == 'sell_side_liquidity':
                    was_above = all(df['low'].iloc[max(0, i - lookback):i] >= level_price * 0.999)
                    swept = df['low'].iloc[i] < level_price
                    rejected = df['close'].iloc[i] > level_price

                    if was_above and swept and rejected:
                        sweep_depth = (level_price - df['low'].iloc[i]) / (level_price + 1e-10)
                        wick = min(df['open'].iloc[i], df['close'].iloc[i]) - df['low'].iloc[i]
                        rng = df['high'].iloc[i] - df['low'].iloc[i]
                        rejection_ratio = wick / (rng + 1e-10)

                        vol_avg = df['volume'].iloc[max(0, i - 20):i].mean()
                        vol_spike = df['volume'].iloc[i] / (vol_avg + 1e-10)

                        liquidity_quality = min(touches / 5, 1.0)

                        strength = min(
                            rejection_ratio * 0.25 +
                            vol_spike * 0.1 +
                            liquidity_quality * 0.35 +
                            min(sweep_depth * 100, 1) * 0.15 +
                            (0.15 if df['close'].iloc[i] > df['open'].iloc[i] else 0),
                            1.0
                        )

                        sweeps.append({
                            'index': i,
                            'timestamp': df.index[i],
                            'level_price': level_price,
                            'sweep_price': float(df['low'].iloc[i]),
                            'close_price': float(df['close'].iloc[i]),
                            'type': 'equal_low_sweep',
                            'direction': 'bullish',
                            'touches': touches,
                            'sweep_depth': float(sweep_depth),
                            'rejection_ratio': float(rejection_ratio),
                            'volume_spike': float(vol_spike),
                            'liquidity_quality': float(liquidity_quality),
                            'strength': float(strength),
                            'grade': self._grade(strength)
                        })

        return sweeps

    # ============================================
    # 3. Session Sweep (Judas Swing)
    # ============================================

    def detect_session_sweep(self, df, session='asian'):
        """شناسایی Judas Swing - سوئیپ رنج سشن قبلی"""
        sweeps = []

        if session == 'asian':
            range_start = dtime(0, 0)
            range_end = dtime(8, 0)
            sweep_start = dtime(7, 0)
            sweep_end = dtime(10, 0)
        elif session == 'london':
            range_start = dtime(8, 0)
            range_end = dtime(12, 0)
            sweep_start = dtime(12, 0)
            sweep_end = dtime(15, 0)
        else:
            return sweeps

        try:
            dates = df.index.date
            unique_dates = sorted(set(dates))

            for date in unique_dates:
                day_mask = dates == date
                day_df = df[day_mask]

                # Session range
                range_mask = (day_df.index.time >= range_start) & (day_df.index.time < range_end)
                range_df = day_df[range_mask]

                if range_df.empty or len(range_df) < 3:
                    continue

                session_high = range_df['high'].max()
                session_low = range_df['low'].min()
                session_range = session_high - session_low

                if session_range <= 0:
                    continue

                # Sweep period
                sweep_mask = (day_df.index.time >= sweep_start) & (day_df.index.time < sweep_end)
                sweep_df = day_df[sweep_mask]

                for i in range(len(sweep_df)):
                    row = sweep_df.iloc[i]

                    # Sweep above session high then close below
                    if row['high'] > session_high and row['close'] < session_high:
                        wick = row['high'] - max(row['open'], row['close'])
                        rng = row['high'] - row['low']

                        sweeps.append({
                            'index': sweep_df.index[i],
                            'timestamp': sweep_df.index[i],
                            'session': session,
                            'session_level': float(session_high),
                            'sweep_price': float(row['high']),
                            'close_price': float(row['close']),
                            'session_range': float(session_range),
                            'type': 'judas_swing_high',
                            'direction': 'bearish',
                            'rejection_ratio': float(wick / (rng + 1e-10)),
                            'strength': float(min(wick / (rng + 1e-10) * 1.5, 1.0)),
                            'grade': self._grade(min(wick / (rng + 1e-10) * 1.5, 1.0))
                        })

                    # Sweep below session low then close above
                    if row['low'] < session_low and row['close'] > session_low:
                        wick = min(row['open'], row['close']) - row['low']
                        rng = row['high'] - row['low']

                        sweeps.append({
                            'index': sweep_df.index[i],
                            'timestamp': sweep_df.index[i],
                            'session': session,
                            'session_level': float(session_low),
                            'sweep_price': float(row['low']),
                            'close_price': float(row['close']),
                            'session_range': float(session_range),
                            'type': 'judas_swing_low',
                            'direction': 'bullish',
                            'rejection_ratio': float(wick / (rng + 1e-10)),
                            'strength': float(min(wick / (rng + 1e-10) * 1.5, 1.0)),
                            'grade': self._grade(min(wick / (rng + 1e-10) * 1.5, 1.0))
                        })
        except Exception as e:
            self.logger.debug(f"Session sweep error: {e}")

        return sweeps

    # ============================================
    # 4. Smart Money Trap (حرکت فریبنده)
    # ============================================

    def detect_smart_money_trap(self, df, lookback=20):
        """
        الگوی تله اسمارت مانی:
        - بریک‌اوت جعلی + بازگشت سریع
        - حجم بالا در بریک‌اوت + حجم بالاتر در بازگشت
        """
        traps = []
        if len(df) < lookback + 5:
            return traps

        atr = calculate_atr(df, 14)

        for i in range(lookback, len(df) - 2):
            atr_val = atr.iloc[i] if not np.isnan(atr.iloc[i]) else 0
            if atr_val == 0:
                continue

            # Recent range
            recent_high = df['high'].iloc[i - lookback:i].max()
            recent_low = df['low'].iloc[i - lookback:i].min()

            vol_avg = df['volume'].iloc[i - lookback:i].mean()

            # Bullish trap: breakout بالا + بازگشت
            if df['high'].iloc[i] > recent_high:
                breakout_vol = df['volume'].iloc[i]

                # بررسی بازگشت در 1-2 کندل بعد
                for j in range(1, min(3, len(df) - i)):
                    next_idx = i + j
                    if df['close'].iloc[next_idx] < recent_high:
                        reversal_vol = df['volume'].iloc[next_idx]

                        if reversal_vol > breakout_vol * 0.8:
                            reversal_body = abs(df['close'].iloc[next_idx] - df['open'].iloc[next_idx])

                            strength = min(
                                (reversal_vol / (vol_avg + 1e-10)) * 0.3 +
                                (reversal_body / (atr_val + 1e-10)) * 0.3 +
                                ((df['high'].iloc[i] - df['close'].iloc[next_idx]) / (atr_val + 1e-10)) * 0.2 +
                                (breakout_vol / (vol_avg + 1e-10)) * 0.1 +
                                0.1,
                                1.0
                            )

                            traps.append({
                                'index': next_idx,
                                'timestamp': df.index[next_idx],
                                'breakout_price': float(df['high'].iloc[i]),
                                'recovery_price': float(df['close'].iloc[next_idx]),
                                'range_level': float(recent_high),
                                'type': 'bull_trap_breakout',
                                'direction': 'bearish',
                                'breakout_volume': float(breakout_vol),
                                'reversal_volume': float(reversal_vol),
                                'volume_ratio': float(reversal_vol / (breakout_vol + 1e-10)),
                                'strength': float(strength),
                                'grade': self._grade(strength),
                                'candles_to_reverse': j
                            })
                        break

            # Bearish trap: breakout پایین + بازگشت
            if df['low'].iloc[i] < recent_low:
                breakout_vol = df['volume'].iloc[i]

                for j in range(1, min(3, len(df) - i)):
                    next_idx = i + j
                    if df['close'].iloc[next_idx] > recent_low:
                        reversal_vol = df['volume'].iloc[next_idx]

                        if reversal_vol > breakout_vol * 0.8:
                            reversal_body = abs(df['close'].iloc[next_idx] - df['open'].iloc[next_idx])

                            strength = min(
                                (reversal_vol / (vol_avg + 1e-10)) * 0.3 +
                                (reversal_body / (atr_val + 1e-10)) * 0.3 +
                                ((df['close'].iloc[next_idx] - df['low'].iloc[i]) / (atr_val + 1e-10)) * 0.2 +
                                (breakout_vol / (vol_avg + 1e-10)) * 0.1 +
                                0.1,
                                1.0
                            )

                            traps.append({
                                'index': next_idx,
                                'timestamp': df.index[next_idx],
                                'breakout_price': float(df['low'].iloc[i]),
                                'recovery_price': float(df['close'].iloc[next_idx]),
                                'range_level': float(recent_low),
                                'type': 'bear_trap_breakout',
                                'direction': 'bullish',
                                'breakout_volume': float(breakout_vol),
                                'reversal_volume': float(reversal_vol),
                                'volume_ratio': float(reversal_vol / (breakout_vol + 1e-10)),
                                'strength': float(strength),
                                'grade': self._grade(strength),
                                'candles_to_reverse': j
                            })
                        break

        return traps

    # ============================================
    # Utility Functions
    # ============================================

    def _calc_strength(self, depth, rejection, vol_spike, has_conf, conf_str, has_disp):
        s = (
            min(depth * 50, 0.3) * 0.15 +
            rejection * 0.25 +
            min(vol_spike / 3, 1) * 0.2 +
            (0.15 if has_conf else 0) +
            min(conf_str * 0.5, 0.1) +
            (0.15 if has_disp else 0)
        )
        return float(min(max(s, 0), 1.0))

    def _grade(self, strength):
        if strength >= 0.85:
            return 'A+'
        elif strength >= 0.7:
            return 'A'
        elif strength >= 0.55:
            return 'B'
        elif strength >= 0.4:
            return 'C'
        return 'D'

    # ============================================
    # Full Analysis
    # ============================================

    def analyze(self, df, liquidity_levels=None, swing_points=None):
        """تحلیل کامل Stop Hunt"""
        results = {
            'swing_hunts': [],
            'equal_sweeps': [],
            'session_sweeps': [],
            'smart_traps': [],
            'all': [],
            'recent': [],
            'has_recent_hunt': False,
            'last_hunt': None,
            'bullish_hunts': [],
            'bearish_hunts': [],
            'best_hunt': None
        }

        if df.empty or len(df) < 15:
            return results

        # 1. Swing stop hunts
        if swing_points:
            results['swing_hunts'] = self.detect_swing_stop_hunt(df, swing_points)

        # 2. Equal level sweeps
        if liquidity_levels:
            results['equal_sweeps'] = self.detect_equal_level_sweep(df, liquidity_levels)

        # 3. Session sweeps
        try:
            results['session_sweeps'] = (
                self.detect_session_sweep(df, 'asian') +
                self.detect_session_sweep(df, 'london')
            )
        except:
            pass

        # 4. Smart money traps
        results['smart_traps'] = self.detect_smart_money_trap(df)

        # Combine all
        all_hunts = (
            results['swing_hunts'] +
            results['equal_sweeps'] +
            results['session_sweeps'] +
            results['smart_traps']
        )

        all_hunts.sort(key=lambda x: str(x.get('timestamp', '')))
        results['all'] = all_hunts

        # Recent (last 20 candles)
       # Recent (last 20 candles)
        recent_threshold = len(df) - 20
        results['recent'] = [
            h for h in all_hunts
            if (isinstance(h.get('index'), pd.Timestamp) and df.index.get_loc(h.get('index')) >= recent_threshold)
               or (isinstance(h.get('index'), int) and h.get('index') >= recent_threshold)
        ]

        results['has_recent_hunt'] = len(results['recent']) > 0

        # Separate by direction
        results['bullish_hunts'] = [h for h in results['recent'] if h.get('direction') == 'bullish']
        results['bearish_hunts'] = [h for h in results['recent'] if h.get('direction') == 'bearish']

        # Separate by direction
        results['bullish_hunts'] = [h for h in results['recent'] if h.get('direction') == 'bullish']
        results['bearish_hunts'] = [h for h in results['recent'] if h.get('direction') == 'bearish']

        # Best recent hunt
        if results['recent']:
            results['best_hunt'] = max(results['recent'], key=lambda x: x.get('strength', 0))
            results['last_hunt'] = results['recent'][-1]

        return results
