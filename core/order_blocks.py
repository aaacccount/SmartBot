"""
🏛️ Order Blocks - Professional Edition

Validation Criteria:
1. ✅ Displacement after OB (حرکت قوی بعد از OB)
2. ✅ Volume Confirmation (حجم بالا)
3. ✅ Imbalance/FVG Creation (ایجاد FVG)
4. ✅ BOS after OB (شکست ساختار بعدی)
5. ✅ Freshness (تازگی - تست نشده)
6. ✅ Institutional Footprint (ردپای نهادی)
7. ✅ Multi-touch Invalidation
8. ✅ VP Integration (حجم در محدوده OB)
9. ✅ Grading System (A+ to D)
"""
import pandas as pd
import numpy as np
from utils.logger import get_logger
from utils.helpers import calculate_atr


class OrderBlocks:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("OrderBlocks")
        self.lookback = config.get('smc', {}).get('ob_lookback', 20)
        self.mitigation_threshold = config.get('smc', {}).get('mitigation_threshold', 0.5)
        self.min_quality = config.get('smc', {}).get('min_ob_quality', 0.3)

    def find_bullish_ob(self, df, bos_signals=None):
        """شناسایی اردربلاک صعودی با اعتبارسنجی کامل"""
        obs = []
        if len(df) < 5:
            return obs

        close = df['close'].values
        open_v = df['open'].values
        high = df['high'].values
        low = df['low'].values
        vol = df['volume'].values

        atr = calculate_atr(df, 14)

        for i in range(2, len(df) - 1):
            # شرط پایه: کندل نزولی + کندل صعودی بعدی که engulf کنه
            is_bearish = close[i] < open_v[i]
            is_bullish_next = close[i + 1] > open_v[i + 1] if i + 1 < len(df) else False
            engulfs = close[i + 1] > high[i] if i + 1 < len(df) else False

            if not (is_bearish and is_bullish_next and engulfs):
                continue

            atr_val = atr.iloc[i] if not np.isnan(atr.iloc[i]) else 0
            if atr_val == 0:
                continue

            # ===== VALIDATION CHECKS =====

            quality_score = 0
            validations = {}

            # 1. Volume Confirmation
            vol_avg = np.mean(vol[max(0, i - 20):i]) if i > 20 else np.mean(vol[:i + 1])
            vol_ratio = vol[i + 1] / (vol_avg + 1e-10)
            vol_ob_ratio = vol[i] / (vol_avg + 1e-10)

            if vol_ratio > 2.0:
                quality_score += 0.2
                validations['volume'] = {'status': 'strong', 'ratio': float(vol_ratio)}
            elif vol_ratio > 1.3:
                quality_score += 0.12
                validations['volume'] = {'status': 'moderate', 'ratio': float(vol_ratio)}
            elif vol_ratio > 1.0:
                quality_score += 0.05
                validations['volume'] = {'status': 'weak', 'ratio': float(vol_ratio)}
            else:
                validations['volume'] = {'status': 'failed', 'ratio': float(vol_ratio)}

            # 2. Displacement (حرکت قوی بعد از OB)
            displacement_body = abs(close[i + 1] - open_v[i + 1])
            displacement_ratio = displacement_body / (atr_val + 1e-10)

            if displacement_ratio > 2.0:
                quality_score += 0.2
                validations['displacement'] = {'status': 'strong', 'ratio': float(displacement_ratio)}
            elif displacement_ratio > 1.2:
                quality_score += 0.12
                validations['displacement'] = {'status': 'moderate', 'ratio': float(displacement_ratio)}
            else:
                quality_score += 0.03
                validations['displacement'] = {'status': 'weak', 'ratio': float(displacement_ratio)}

            # 3. FVG/Imbalance Creation
            creates_fvg = False
            if i + 2 < len(df):
                gap = low[i + 2] - high[i]  # فاصله بین کندل قبل OB و 2 تا بعد
                if gap > 0:
                    creates_fvg = True
                    quality_score += 0.15
                    validations['fvg'] = {'status': 'created', 'size': float(gap / atr_val)}
                else:
                    validations['fvg'] = {'status': 'none'}

            # 4. BOS Confirmation (آیا بعد از OB شکست ساختار شده)
            bos_confirmed = False
            if bos_signals:
                for bos in bos_signals:
                    if (bos['index'] > i and bos['index'] <= i + 10 and
                            bos['direction'] == 'bullish'):
                        bos_confirmed = True
                        quality_score += 0.15
                        validations['bos'] = {'status': 'confirmed', 'index': bos['index']}
                        break
                if not bos_confirmed:
                    validations['bos'] = {'status': 'pending'}

            # 5. Body-to-Wick Ratio of OB candle
            ob_body = abs(close[i] - open_v[i])
            ob_range = high[i] - low[i]
            if ob_range > 0:
                body_ratio = ob_body / ob_range
                if body_ratio > 0.7:
                    quality_score += 0.1
                    validations['candle_quality'] = {'status': 'clean', 'ratio': float(body_ratio)}
                elif body_ratio > 0.5:
                    quality_score += 0.05
                    validations['candle_quality'] = {'status': 'moderate', 'ratio': float(body_ratio)}
                else:
                    validations['candle_quality'] = {'status': 'messy', 'ratio': float(body_ratio)}

            # 6. Institutional Footprint (consecutive candles before)
            consecutive_down = 0
            for k in range(i, max(i - 5, -1), -1):
                if close[k] < open_v[k]:
                    consecutive_down += 1
                else:
                    break

            if consecutive_down >= 3:
                quality_score += 0.1
                validations['institutional'] = {'status': 'strong', 'consecutive': consecutive_down}
            elif consecutive_down >= 2:
                quality_score += 0.05
                validations['institutional'] = {'status': 'moderate', 'consecutive': consecutive_down}
            else:
                validations['institutional'] = {'status': 'weak', 'consecutive': consecutive_down}

            # 7. OB size relative to ATR
            ob_size = high[i] - low[i]
            size_ratio = ob_size / (atr_val + 1e-10)
            if 0.3 <= size_ratio <= 1.5:
                quality_score += 0.1
                validations['size'] = {'status': 'optimal', 'ratio': float(size_ratio)}
            elif size_ratio < 0.3:
                validations['size'] = {'status': 'too_small', 'ratio': float(size_ratio)}
            else:
                quality_score += 0.03
                validations['size'] = {'status': 'too_large', 'ratio': float(size_ratio)}

            # Final quality (0 to 1)
            quality = min(quality_score, 1.0)

            if quality < self.min_quality:
                continue

            # Grade
            grade = self._grade(quality)

            ob = {
                'index': i,
                'timestamp': df.index[i],
                'high': float(high[i]),
                'low': float(low[i]),
                'open': float(open_v[i]),
                'close': float(close[i]),
                'mid': float((high[i] + low[i]) / 2),
                'type': 'bullish_ob',
                'quality': quality,
                'grade': grade,
                'volume_ratio': float(vol_ratio),
                'displacement_ratio': float(displacement_ratio),
                'creates_fvg': creates_fvg,
                'bos_confirmed': bos_confirmed,
                'validations': validations,
                'mitigated': False,
                'tested': 0,
                'fresh': True,
                'size_atr': float(size_ratio)
            }

            obs.append(ob)

        return obs

    def find_bearish_ob(self, df, bos_signals=None):
        """شناسایی اردربلاک نزولی با اعتبارسنجی کامل"""
        obs = []
        if len(df) < 5:
            return obs

        close = df['close'].values
        open_v = df['open'].values
        high = df['high'].values
        low = df['low'].values
        vol = df['volume'].values

        atr = calculate_atr(df, 14)

        for i in range(2, len(df) - 1):
            is_bullish = close[i] > open_v[i]
            is_bearish_next = close[i + 1] < open_v[i + 1] if i + 1 < len(df) else False
            engulfs = close[i + 1] < low[i] if i + 1 < len(df) else False

            if not (is_bullish and is_bearish_next and engulfs):
                continue

            atr_val = atr.iloc[i] if not np.isnan(atr.iloc[i]) else 0
            if atr_val == 0:
                continue

            quality_score = 0
            validations = {}

            # 1. Volume
            vol_avg = np.mean(vol[max(0, i - 20):i]) if i > 20 else np.mean(vol[:i + 1])
            vol_ratio = vol[i + 1] / (vol_avg + 1e-10)

            if vol_ratio > 2.0:
                quality_score += 0.2
                validations['volume'] = {'status': 'strong', 'ratio': float(vol_ratio)}
            elif vol_ratio > 1.3:
                quality_score += 0.12
                validations['volume'] = {'status': 'moderate', 'ratio': float(vol_ratio)}
            elif vol_ratio > 1.0:
                quality_score += 0.05
                validations['volume'] = {'status': 'weak', 'ratio': float(vol_ratio)}
            else:
                validations['volume'] = {'status': 'failed', 'ratio': float(vol_ratio)}

            # 2. Displacement
            displacement_body = abs(close[i + 1] - open_v[i + 1])
            displacement_ratio = displacement_body / (atr_val + 1e-10)

            if displacement_ratio > 2.0:
                quality_score += 0.2
                validations['displacement'] = {'status': 'strong', 'ratio': float(displacement_ratio)}
            elif displacement_ratio > 1.2:
                quality_score += 0.12
                validations['displacement'] = {'status': 'moderate', 'ratio': float(displacement_ratio)}
            else:
                quality_score += 0.03
                validations['displacement'] = {'status': 'weak', 'ratio': float(displacement_ratio)}

            # 3. FVG
            creates_fvg = False
            if i + 2 < len(df):
                gap = low[i] - high[i + 2]
                if gap > 0:
                    creates_fvg = True
                    quality_score += 0.15
                    validations['fvg'] = {'status': 'created', 'size': float(gap / atr_val)}
                else:
                    validations['fvg'] = {'status': 'none'}

            # 4. BOS
            bos_confirmed = False
            if bos_signals:
                for bos in bos_signals:
                    if (bos['index'] > i and bos['index'] <= i + 10 and
                            bos['direction'] == 'bearish'):
                        bos_confirmed = True
                        quality_score += 0.15
                        validations['bos'] = {'status': 'confirmed'}
                        break
                if not bos_confirmed:
                    validations['bos'] = {'status': 'pending'}

            # 5. Candle quality
            ob_body = abs(close[i] - open_v[i])
            ob_range = high[i] - low[i]
            if ob_range > 0:
                body_ratio = ob_body / ob_range
                if body_ratio > 0.7:
                    quality_score += 0.1
                    validations['candle_quality'] = {'status': 'clean', 'ratio': float(body_ratio)}
                elif body_ratio > 0.5:
                    quality_score += 0.05
                    validations['candle_quality'] = {'status': 'moderate', 'ratio': float(body_ratio)}
                else:
                    validations['candle_quality'] = {'status': 'messy', 'ratio': float(body_ratio)}

            # 6. Institutional
            consecutive_up = 0
            for k in range(i, max(i - 5, -1), -1):
                if close[k] > open_v[k]:
                    consecutive_up += 1
                else:
                    break

            if consecutive_up >= 3:
                quality_score += 0.1
                validations['institutional'] = {'status': 'strong', 'consecutive': consecutive_up}
            elif consecutive_up >= 2:
                quality_score += 0.05
                validations['institutional'] = {'status': 'moderate', 'consecutive': consecutive_up}
            else:
                validations['institutional'] = {'status': 'weak', 'consecutive': consecutive_up}

            # 7. Size
            ob_size = high[i] - low[i]
            size_ratio = ob_size / (atr_val + 1e-10)
            if 0.3 <= size_ratio <= 1.5:
                quality_score += 0.1
                validations['size'] = {'status': 'optimal', 'ratio': float(size_ratio)}
            elif size_ratio < 0.3:
                validations['size'] = {'status': 'too_small', 'ratio': float(size_ratio)}
            else:
                quality_score += 0.03
                validations['size'] = {'status': 'too_large', 'ratio': float(size_ratio)}

            quality = min(quality_score, 1.0)
            if quality < self.min_quality:
                continue

            grade = self._grade(quality)

            ob = {
                'index': i,
                'timestamp': df.index[i],
                'high': float(high[i]),
                'low': float(low[i]),
                'open': float(open_v[i]),
                'close': float(close[i]),
                'mid': float((high[i] + low[i]) / 2),
                'type': 'bearish_ob',
                'quality': quality,
                'grade': grade,
                'volume_ratio': float(vol_ratio),
                'displacement_ratio': float(displacement_ratio),
                'creates_fvg': creates_fvg,
                'bos_confirmed': bos_confirmed,
                'validations': validations,
                'mitigated': False,
                'tested': 0,
                'fresh': True,
                'size_atr': float(size_ratio)
            }

            obs.append(ob)

        return obs

    def check_mitigation(self, ob, current_price):
        """بررسی mitigation اردربلاک"""
        if ob['type'] == 'bullish_ob':
            threshold = ob['low'] + (ob['high'] - ob['low']) * self.mitigation_threshold
            if current_price <= ob['low'] * 0.998:
                ob['mitigated'] = True
            elif current_price <= threshold:
                ob['tested'] += 1
                ob['fresh'] = False
        elif ob['type'] == 'bearish_ob':
            threshold = ob['high'] - (ob['high'] - ob['low']) * self.mitigation_threshold
            if current_price >= ob['high'] * 1.002:
                ob['mitigated'] = True
            elif current_price >= threshold:
                ob['tested'] += 1
                ob['fresh'] = False
        return ob

    def update_obs(self, obs, current_price, max_tests=3):
        """آپدیت وضعیت اردربلاک‌ها"""
        active = []
        for ob in obs:
            ob = self.check_mitigation(ob, current_price)
            if not ob['mitigated'] and ob['tested'] <= max_tests:
                active.append(ob)
        return active

    def validate_with_vp(self, obs, volume_profile_data):
        """اعتبارسنجی با Volume Profile"""
        if volume_profile_data is None:
            return obs

        try:
            from core.volume_profile import VolumeProfile
            vp = VolumeProfile(self.config)

            for ob in obs:
                enhanced_quality = vp.validate_order_block(ob, volume_profile_data.get('profile', {}))
                ob['quality_with_vp'] = enhanced_quality
                ob['vp_validated'] = enhanced_quality > ob['quality']

                if ob['vp_validated']:
                    ob['grade'] = self._grade(enhanced_quality)
        except:
            pass

        return obs

    def _grade(self, quality):
        if quality >= 0.85:
            return 'A+'
        elif quality >= 0.7:
            return 'A'
        elif quality >= 0.55:
            return 'B'
        elif quality >= 0.4:
            return 'C'
        return 'D'

    def find_all(self, df, bos_signals=None):
        """شناسایی همه اردربلاک‌ها"""
        bullish = self.find_bullish_ob(df, bos_signals)
        bearish = self.find_bearish_ob(df, bos_signals)

        all_obs = bullish + bearish
        all_obs.sort(key=lambda x: x['index'])

        # Stats
        a_plus = len([o for o in all_obs if o['grade'] == 'A+'])
        a_grade = len([o for o in all_obs if o['grade'] == 'A'])
        b_grade = len([o for o in all_obs if o['grade'] == 'B'])

        return {
            'bullish': bullish,
            'bearish': bearish,
            'all': all_obs,
            'fresh_bullish': [o for o in bullish if o['fresh']],
            'fresh_bearish': [o for o in bearish if o['fresh']],
            'high_quality': [o for o in all_obs if o['grade'] in ('A+', 'A')],
            'stats': {
                'total': len(all_obs),
                'bullish': len(bullish),
                'bearish': len(bearish),
                'a_plus': a_plus,
                'a_grade': a_grade,
                'b_grade': b_grade,
                'avg_quality': float(np.mean([o['quality'] for o in all_obs])) if all_obs else 0
            }
        }
