"""
📊 Volume Profile - تحلیل پروفایل حجم
- Fixed Range Volume Profile (FRVP)
- Session Volume Profile (SVP)
- POC, VAH, VAL
- HVN/LVN Detection
- Volume Delta
- Institutional Activity Detection
"""
import numpy as np
import pandas as pd
from utils.logger import get_logger
from utils.helpers import calculate_atr


class VolumeProfile:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("VolumeProfile")
        self.default_bins = config.get('volume_profile', {}).get('bins', 50)
        self.va_percentage = config.get('volume_profile', {}).get('value_area_pct', 70)
        self.hvn_threshold = config.get('volume_profile', {}).get('hvn_threshold', 1.5)
        self.lvn_threshold = config.get('volume_profile', {}).get('lvn_threshold', 0.5)

    # ============================================
    # 📊 Core Volume Profile
    # ============================================

    def calculate(self, df, bins=None, start_idx=None, end_idx=None):
        """
        محاسبه Volume Profile کامل
        """
        if df.empty or len(df) < 5:
            return None

        if bins is None:
            bins = self.default_bins

        if start_idx is not None and end_idx is not None:
            df_slice = df.iloc[start_idx:end_idx]
        else:
            df_slice = df

        if df_slice.empty:
            return None

        price_high = df_slice['high'].max()
        price_low = df_slice['low'].min()
        price_range = price_high - price_low

        if price_range <= 0:
            return None

        # ساخت price levels
        price_levels = np.linspace(price_low, price_high, bins + 1)
        level_mids = (price_levels[:-1] + price_levels[1:]) / 2
        bin_size = price_levels[1] - price_levels[0]

        # محاسبه حجم در هر سطح
        volume_at_price = np.zeros(bins)
        buy_volume = np.zeros(bins)
        sell_volume = np.zeros(bins)
        trade_count = np.zeros(bins)

        for i in range(len(df_slice)):
            row = df_slice.iloc[i]
            candle_high = row['high']
            candle_low = row['low']
            candle_open = row['open']
            candle_close = row['close']
            candle_volume = row['volume']
            candle_range = candle_high - candle_low

            if candle_range <= 0:
                continue

            # توزیع حجم در بین سطوح قیمتی که کندل پوشش میده
            for j in range(bins):
                level_low = price_levels[j]
                level_high = price_levels[j + 1]

                # چقدر از کندل با این سطح overlap داره
                overlap_low = max(candle_low, level_low)
                overlap_high = min(candle_high, level_high)

                if overlap_high > overlap_low:
                    overlap_pct = (overlap_high - overlap_low) / candle_range
                    level_volume = candle_volume * overlap_pct

                    volume_at_price[j] += level_volume
                    trade_count[j] += overlap_pct

                    # تفکیک خرید/فروش
                    if candle_close >= candle_open:
                        buy_volume[j] += level_volume * 0.6
                        sell_volume[j] += level_volume * 0.4
                    else:
                        buy_volume[j] += level_volume * 0.4
                        sell_volume[j] += level_volume * 0.6

        total_volume = volume_at_price.sum()
        if total_volume == 0:
            return None

        # POC (Point of Control)
        poc_idx = np.argmax(volume_at_price)
        poc_price = level_mids[poc_idx]
        poc_volume = volume_at_price[poc_idx]

        # Value Area (70% of volume)
        va = self._calculate_value_area(volume_at_price, level_mids, poc_idx)

        # HVN / LVN
        hvn, lvn = self._find_volume_nodes(volume_at_price, level_mids, total_volume, bins)

        # Volume Delta per level
        delta = buy_volume - sell_volume

        # Developing POC (POC over time)
        developing_poc = self._developing_poc(df_slice, bins, price_levels)

        result = {
            'price_levels': price_levels.tolist(),
            'level_mids': level_mids.tolist(),
            'volume_at_price': volume_at_price.tolist(),
            'buy_volume': buy_volume.tolist(),
            'sell_volume': sell_volume.tolist(),
            'delta': delta.tolist(),
            'trade_count': trade_count.tolist(),
            'total_volume': float(total_volume),
            'bin_size': float(bin_size),
            'bins': bins,

            # Key Levels
            'poc': {
                'price': float(poc_price),
                'volume': float(poc_volume),
                'volume_pct': float(poc_volume / total_volume * 100),
                'index': int(poc_idx)
            },
            'value_area': va,

            # Volume Nodes
            'hvn': hvn,
            'lvn': lvn,

            # Price context
            'price_high': float(price_high),
            'price_low': float(price_low),
            'price_range': float(price_range),

            # Developing POC
            'developing_poc': developing_poc,

            # Normalized profile
            'normalized': (volume_at_price / volume_at_price.max()).tolist()
                          if volume_at_price.max() > 0 else volume_at_price.tolist()
        }

        return result

    def _calculate_value_area(self, volume_at_price, level_mids, poc_idx):
        """محاسبه Value Area (70% حجم)"""
        total = volume_at_price.sum()
        target = total * (self.va_percentage / 100)

        va_volume = volume_at_price[poc_idx]
        upper_idx = poc_idx
        lower_idx = poc_idx

        while va_volume < target:
            expand_up = False
            expand_down = False

            # مقایسه حجم بالا و پایین
            up_vol = volume_at_price[upper_idx + 1] if upper_idx + 1 < len(volume_at_price) else 0
            down_vol = volume_at_price[lower_idx - 1] if lower_idx - 1 >= 0 else 0

            if up_vol == 0 and down_vol == 0:
                break

            if up_vol >= down_vol and upper_idx + 1 < len(volume_at_price):
                upper_idx += 1
                va_volume += volume_at_price[upper_idx]
                expand_up = True
            elif lower_idx - 1 >= 0:
                lower_idx -= 1
                va_volume += volume_at_price[lower_idx]
                expand_down = True
            elif upper_idx + 1 < len(volume_at_price):
                upper_idx += 1
                va_volume += volume_at_price[upper_idx]
                expand_up = True
            else:
                break

        vah = float(level_mids[upper_idx])
        val = float(level_mids[lower_idx])

        return {
            'high': vah,
            'low': val,
            'mid': float((vah + val) / 2),
            'volume': float(va_volume),
            'volume_pct': float(va_volume / total * 100),
            'upper_idx': int(upper_idx),
            'lower_idx': int(lower_idx),
            'width': float(vah - val),
            'width_pct': float((vah - val) / ((vah + val) / 2) * 100) if (vah + val) > 0 else 0
        }

    def _find_volume_nodes(self, volume_at_price, level_mids, total_volume, bins):
        """شناسایی HVN و LVN"""
        avg_volume = total_volume / bins
        hvn = []
        lvn = []

        # Smooth volume profile
        if bins > 5:
            kernel_size = max(3, bins // 10)
            smoothed = pd.Series(volume_at_price).rolling(kernel_size, center=True).mean().fillna(
                volume_at_price.mean()).values
        else:
            smoothed = volume_at_price

        for i in range(1, len(volume_at_price) - 1):
            vol = smoothed[i]

            # HVN: local maximum and above average
            if (vol > smoothed[i - 1] and vol > smoothed[i + 1] and
                    vol > avg_volume * self.hvn_threshold):
                hvn.append({
                    'price': float(level_mids[i]),
                    'volume': float(volume_at_price[i]),
                    'volume_pct': float(volume_at_price[i] / total_volume * 100),
                    'strength': float(min(vol / (avg_volume * self.hvn_threshold), 3.0)),
                    'index': int(i),
                    'type': 'hvn'
                })

            # LVN: local minimum and below average
            elif (vol < smoothed[i - 1] and vol < smoothed[i + 1] and
                  vol < avg_volume * self.lvn_threshold):
                lvn.append({
                    'price': float(level_mids[i]),
                    'volume': float(volume_at_price[i]),
                    'volume_pct': float(volume_at_price[i] / total_volume * 100),
                    'weakness': float(min(avg_volume / (vol + 1e-10), 5.0)),
                    'index': int(i),
                    'type': 'lvn'
                })

        # Sort by strength/weakness
        hvn.sort(key=lambda x: x['strength'], reverse=True)
        lvn.sort(key=lambda x: x['weakness'], reverse=True)

        return hvn, lvn

    def _developing_poc(self, df, bins, price_levels):
        """POC در طول زمان (برای تشخیص تغییر روند)"""
        dev_poc = []
        step = max(1, len(df) // 20)

        running_volume = np.zeros(bins)

        for i in range(len(df)):
            row = df.iloc[i]
            candle_range = row['high'] - row['low']
            if candle_range <= 0:
                continue

            for j in range(bins):
                level_low = price_levels[j]
                level_high = price_levels[j + 1]
                overlap_low = max(row['low'], level_low)
                overlap_high = min(row['high'], level_high)

                if overlap_high > overlap_low:
                    overlap_pct = (overlap_high - overlap_low) / candle_range
                    running_volume[j] += row['volume'] * overlap_pct

            if i % step == 0 and i > 0:
                poc_idx = np.argmax(running_volume)
                level_mids = (price_levels[:-1] + price_levels[1:]) / 2
                dev_poc.append({
                    'index': i,
                    'timestamp': df.index[i].isoformat() if hasattr(df.index[i], 'isoformat') else str(df.index[i]),
                    'poc_price': float(level_mids[poc_idx])
                })

        return dev_poc

    # ============================================
    # 🔍 Session Volume Profile
    # ============================================

    def session_profile(self, df, session='full'):
        """Volume Profile برای یک سشن خاص"""
        from datetime import time

        if session == 'asian':
            mask = (df.index.time >= time(0, 0)) & (df.index.time < time(8, 0))
        elif session == 'london':
            mask = (df.index.time >= time(8, 0)) & (df.index.time < time(16, 0))
        elif session == 'newyork':
            mask = (df.index.time >= time(13, 0)) & (df.index.time < time(21, 0))
        else:
            mask = pd.Series(True, index=df.index)

        session_df = df[mask]
        if session_df.empty:
            return None

        return self.calculate(session_df)

    # ============================================
    # 📊 Volume Delta Analysis
    # ============================================

    def cumulative_delta(self, df, lookback=50):
        """محاسبه Delta تجمعی (خرید - فروش)"""
        if df.empty or len(df) < 5:
            return None

        recent = df.tail(lookback)

        deltas = []
        cum_delta = 0

        for i in range(len(recent)):
            row = recent.iloc[i]
            body = row['close'] - row['open']
            candle_range = row['high'] - row['low']

            if candle_range == 0:
                buy_pct = 0.5
            else:
                # نسبت خرید بر اساس محل close در رنج
                buy_pct = (row['close'] - row['low']) / candle_range

            buy_vol = row['volume'] * buy_pct
            sell_vol = row['volume'] * (1 - buy_pct)
            delta = buy_vol - sell_vol
            cum_delta += delta

            deltas.append({
                'index': i,
                'timestamp': recent.index[i],
                'delta': float(delta),
                'cumulative': float(cum_delta),
                'buy_volume': float(buy_vol),
                'sell_volume': float(sell_vol),
                'buy_pct': float(buy_pct * 100)
            })

        # Delta divergence detection
        price_trend = recent['close'].iloc[-1] - recent['close'].iloc[0]
        delta_trend = cum_delta

        divergence = 'none'
        if price_trend > 0 and delta_trend < 0:
            divergence = 'bearish'  # قیمت بالا ولی فروش بیشتره
        elif price_trend < 0 and delta_trend > 0:
            divergence = 'bullish'  # قیمت پایین ولی خرید بیشتره

        return {
            'deltas': deltas,
            'cumulative_delta': float(cum_delta),
            'avg_delta': float(np.mean([d['delta'] for d in deltas])),
            'delta_trend': 'bullish' if cum_delta > 0 else 'bearish',
            'divergence': divergence,
            'divergence_strength': abs(price_trend * cum_delta) if divergence != 'none' else 0
        }

    # ============================================
    # 🏛️ Institutional Activity
    # ============================================

    def detect_institutional_activity(self, df, lookback=50):
        """تشخیص فعالیت نهادی (اسمارت مانی)"""
        if len(df) < lookback:
            return None

        recent = df.tail(lookback)
        vol_avg = recent['volume'].mean()
        vol_std = recent['volume'].std()

        activities = []

        for i in range(5, len(recent)):
            row = recent.iloc[i]
            body = abs(row['close'] - row['open'])
            candle_range = row['high'] - row['low']
            volume = row['volume']

            if candle_range == 0:
                continue

            body_ratio = body / candle_range
            vol_zscore = (volume - vol_avg) / (vol_std + 1e-10)

            # Institutional candle: حجم بالا + بدنه بزرگ
            is_institutional = vol_zscore > 2.0 and body_ratio > 0.6

            # Absorption: حجم بالا + بدنه کوچک (جذب سفارشات)
            is_absorption = vol_zscore > 2.0 and body_ratio < 0.3

            # Exhaustion: حجم خیلی بالا + فتیله بزرگ
            upper_wick = row['high'] - max(row['open'], row['close'])
            lower_wick = min(row['open'], row['close']) - row['low']
            is_exhaustion = (vol_zscore > 2.5 and
                             (upper_wick > body * 2 or lower_wick > body * 2))

            if is_institutional or is_absorption or is_exhaustion:
                if is_institutional:
                    act_type = 'institutional_move'
                    direction = 'bullish' if row['close'] > row['open'] else 'bearish'
                elif is_absorption:
                    act_type = 'absorption'
                    # جذب معمولا قبل از حرکت مخالفه
                    prev_trend = recent['close'].iloc[max(0, i - 5):i].mean()
                    direction = 'bullish' if row['close'] < prev_trend else 'bearish'
                else:
                    act_type = 'exhaustion'
                    direction = 'bearish' if upper_wick > lower_wick else 'bullish'

                activities.append({
                    'index': recent.index[i],
                    'type': act_type,
                    'direction': direction,
                    'volume': float(volume),
                    'volume_zscore': float(vol_zscore),
                    'body_ratio': float(body_ratio),
                    'price': float(row['close']),
                    'strength': float(min(vol_zscore / 4, 1.0))
                })

        return {
            'activities': activities,
            'recent': activities[-5:] if activities else [],
            'institutional_count': len([a for a in activities if a['type'] == 'institutional_move']),
            'absorption_count': len([a for a in activities if a['type'] == 'absorption']),
            'exhaustion_count': len([a for a in activities if a['type'] == 'exhaustion']),
            'dominant_direction': self._get_dominant_direction(activities[-10:]) if activities else 'neutral'
        }

    def _get_dominant_direction(self, activities):
        if not activities:
            return 'neutral'
        bull = sum(1 for a in activities if a['direction'] == 'bullish')
        bear = sum(1 for a in activities if a['direction'] == 'bearish')
        if bull > bear * 1.5:
            return 'bullish'
        elif bear > bull * 1.5:
            return 'bearish'
        return 'neutral'

    # ============================================
    # 🎯 VP + SMC Integration
    # ============================================

    def validate_order_block(self, ob, profile):
        """اعتبارسنجی Order Block با Volume Profile"""
        if profile is None:
            return ob.get('quality', 0.5)

        ob_mid = (ob['high'] + ob['low']) / 2
        ob_range = ob['high'] - ob['low']

        # پیدا کردن حجم در محدوده OB
        ob_volume = 0
        total_levels = 0

        for i, mid in enumerate(profile['level_mids']):
            if ob['low'] <= mid <= ob['high']:
                ob_volume += profile['volume_at_price'][i]
                total_levels += 1

        if profile['total_volume'] == 0:
            return ob.get('quality', 0.5)

        ob_volume_pct = ob_volume / profile['total_volume'] * 100

        # OB نزدیک POC = قوی‌تر
        poc_distance = abs(ob_mid - profile['poc']['price']) / (profile['price_range'] + 1e-10)

        # OB در HVN = قوی‌تر
        in_hvn = any(
            abs(h['price'] - ob_mid) / (profile['price_range'] + 1e-10) < 0.05
            for h in profile['hvn']
        )

        # OB در LVN = ضعیف‌تر (ولی برای FVG خوبه)
        in_lvn = any(
            abs(l['price'] - ob_mid) / (profile['price_range'] + 1e-10) < 0.05
            for l in profile['lvn']
        )

        # امتیازدهی
        base_quality = ob.get('quality', 0.5)

        if ob_volume_pct > 10:
            base_quality += 0.2
        if poc_distance < 0.1:
            base_quality += 0.15
        if in_hvn:
            base_quality += 0.15
        if in_lvn:
            base_quality -= 0.1

        return min(max(base_quality, 0), 1.0)

    def find_vp_support_resistance(self, profile, current_price):
        """پیدا کردن حمایت/مقاومت از Volume Profile"""
        if profile is None:
            return {'supports': [], 'resistances': []}

        supports = []
        resistances = []

        # POC
        poc = profile['poc']
        if poc['price'] < current_price:
            supports.append({
                'price': poc['price'],
                'type': 'poc',
                'strength': poc['volume_pct'] / 100,
                'description': f"POC ({poc['volume_pct']:.1f}% vol)"
            })
        else:
            resistances.append({
                'price': poc['price'],
                'type': 'poc',
                'strength': poc['volume_pct'] / 100,
                'description': f"POC ({poc['volume_pct']:.1f}% vol)"
            })

        # VAH / VAL
        va = profile['value_area']
        if va['high'] > current_price:
            resistances.append({
                'price': va['high'],
                'type': 'vah',
                'strength': 0.8,
                'description': 'Value Area High'
            })
        if va['low'] < current_price:
            supports.append({
                'price': va['low'],
                'type': 'val',
                'strength': 0.8,
                'description': 'Value Area Low'
            })

        # HVN
        for hvn in profile['hvn'][:5]:
            entry = {
                'price': hvn['price'],
                'type': 'hvn',
                'strength': min(hvn['strength'] / 3, 1.0),
                'description': f"HVN ({hvn['volume_pct']:.1f}% vol)"
            }
            if hvn['price'] < current_price:
                supports.append(entry)
            else:
                resistances.append(entry)

        supports.sort(key=lambda x: x['price'], reverse=True)
        resistances.sort(key=lambda x: x['price'])

        return {
            'supports': supports,
            'resistances': resistances,
            'nearest_support': supports[0] if supports else None,
            'nearest_resistance': resistances[0] if resistances else None
        }

    # ============================================
    # 📊 Full Analysis
    # ============================================

    def analyze(self, df, current_price=None):
        """تحلیل کامل Volume Profile"""
        if df.empty or len(df) < 10:
            return None

        if current_price is None:
            current_price = df['close'].iloc[-1]

        # Full profile
        profile = self.calculate(df)
        if profile is None:
            return None

        # Recent profile (آخرین 20%)
        recent_start = int(len(df) * 0.8)
        recent_profile = self.calculate(df, start_idx=recent_start)

        # Cumulative delta
        delta = self.cumulative_delta(df)

        # Institutional activity
        institutional = self.detect_institutional_activity(df)

        # S/R levels
        sr = self.find_vp_support_resistance(profile, current_price)

        # Price position relative to VP
        poc_price = profile['poc']['price']
        va_high = profile['value_area']['high']
        va_low = profile['value_area']['low']

        if current_price > va_high:
            price_position = 'above_va'
            bias = 'bullish_momentum'
        elif current_price > poc_price:
            price_position = 'upper_va'
            bias = 'mild_bullish'
        elif current_price > va_low:
            price_position = 'lower_va'
            bias = 'mild_bearish'
        else:
            price_position = 'below_va'
            bias = 'bearish_momentum'

        # POC migration (آیا POC داره جابجا میشه؟)
        poc_migration = 'stable'
        dev_poc = profile.get('developing_poc', [])
        if len(dev_poc) >= 3:
            recent_pocs = [p['poc_price'] for p in dev_poc[-3:]]
            poc_trend = recent_pocs[-1] - recent_pocs[0]
            if poc_trend > profile['price_range'] * 0.05:
                poc_migration = 'migrating_up'
            elif poc_trend < -profile['price_range'] * 0.05:
                poc_migration = 'migrating_down'

        # Volume distribution shape
        vol_array = np.array(profile['volume_at_price'])
        vol_skew = float(pd.Series(vol_array).skew())
        if vol_skew > 0.5:
            distribution = 'bottom_heavy'  # حجم بیشتر پایین = احتمال صعود
        elif vol_skew < -0.5:
            distribution = 'top_heavy'  # حجم بیشتر بالا = احتمال نزول
        else:
            distribution = 'balanced'

        return {
            'profile': profile,
            'recent_profile': recent_profile,
            'delta': delta,
            'institutional': institutional,
            'support_resistance': sr,

            'current_price': float(current_price),
            'price_position': price_position,
            'bias': bias,
            'poc_migration': poc_migration,
            'distribution': distribution,
            'volume_skew': vol_skew,

            # Quick reference
            'poc': profile['poc'],
            'vah': profile['value_area']['high'],
            'val': profile['value_area']['low'],
            'va_width_pct': profile['value_area']['width_pct'],
            'hvn_count': len(profile['hvn']),
            'lvn_count': len(profile['lvn']),

            # Confluence score modifier
            'score_modifier': self._calculate_score_modifier(
                price_position, delta, institutional, poc_migration, distribution
            )
        }

    def _calculate_score_modifier(self, price_position, delta, institutional, poc_migration, distribution):
        """محاسبه اصلاح‌کننده امتیاز برای confluence"""
        modifier = 0

        # Price position
        if price_position == 'above_va':
            modifier += 1.5  # bullish
        elif price_position == 'below_va':
            modifier -= 1.5  # bearish

        # Delta
        if delta:
            if delta['divergence'] == 'bullish':
                modifier += 2.0
            elif delta['divergence'] == 'bearish':
                modifier -= 2.0
            elif delta['delta_trend'] == 'bullish':
                modifier += 0.5
            elif delta['delta_trend'] == 'bearish':
                modifier -= 0.5

        # Institutional
        if institutional:
            dom = institutional.get('dominant_direction', 'neutral')
            if dom == 'bullish':
                modifier += 1.5
            elif dom == 'bearish':
                modifier -= 1.5

        # POC migration
        if poc_migration == 'migrating_up':
            modifier += 1.0
        elif poc_migration == 'migrating_down':
            modifier -= 1.0

        # Distribution
        if distribution == 'bottom_heavy':
            modifier += 0.5
        elif distribution == 'top_heavy':
            modifier -= 0.5

        return modifier
