import numpy as np
from utils.logger import get_logger


class PremiumDiscount:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("PremiumDiscount")

    def calculate_zones(self, swing_high, swing_low):
        if swing_high <= swing_low:
            return None
        range_size = swing_high - swing_low
        equilibrium = (swing_high + swing_low) / 2

        return {
            'swing_high': swing_high,
            'swing_low': swing_low,
            'range': range_size,
            'equilibrium': equilibrium,
            'premium_zone': {'high': swing_high, 'low': equilibrium},
            'discount_zone': {'high': equilibrium, 'low': swing_low},
            'ote_bullish': {
                'high': swing_high - (range_size * 0.618),
                'low': swing_high - (range_size * 0.786),
                'sweet_spot': swing_high - (range_size * 0.705)
            },
            'ote_bearish': {
                'high': swing_low + (range_size * 0.786),
                'low': swing_low + (range_size * 0.618),
                'sweet_spot': swing_low + (range_size * 0.705)
            },
            'deep_discount': {'high': swing_low + (range_size * 0.236), 'low': swing_low},
            'deep_premium': {'high': swing_high, 'low': swing_high - (range_size * 0.236)},
            'fib_levels': {
                '0.0': swing_low,
                '0.236': swing_low + range_size * 0.236,
                '0.382': swing_low + range_size * 0.382,
                '0.5': equilibrium,
                '0.618': swing_low + range_size * 0.618,
                '0.705': swing_low + range_size * 0.705,
                '0.786': swing_low + range_size * 0.786,
                '0.886': swing_low + range_size * 0.886,
                '1.0': swing_high
            }
        }

    def get_price_position(self, current_price, zones):
        if zones is None:
            return {'zone': 'unknown', 'bias': 'neutral', 'position_pct': 50, 'in_ote': False}

        eq = zones['equilibrium']
        sh = zones['swing_high']
        sl = zones['swing_low']
        range_size = zones['range']

        if range_size == 0:
            return {'zone': 'neutral', 'bias': 'neutral', 'position_pct': 50, 'in_ote': False}

        position_pct = ((current_price - sl) / range_size) * 100
        position_pct = max(0, min(100, position_pct))

        if current_price > zones['deep_premium']['low']:
            zone = 'deep_premium'
            bias = 'strong_sell'
            score = -3
        elif current_price > eq:
            zone = 'premium'
            bias = 'sell'
            score = -2
        elif current_price < zones['deep_discount']['high']:
            zone = 'deep_discount'
            bias = 'strong_buy'
            score = 3
        elif current_price < eq:
            zone = 'discount'
            bias = 'buy'
            score = 2
        else:
            zone = 'equilibrium'
            bias = 'neutral'
            score = 0

        in_ote_bull = (zones['ote_bullish']['low'] <= current_price <= zones['ote_bullish']['high'])
        in_ote_bear = (zones['ote_bearish']['low'] <= current_price <= zones['ote_bearish']['high'])

        return {
            'zone': zone,
            'bias': bias,
            'score': score,
            'position_pct': position_pct,
            'in_ote_bullish': in_ote_bull,
            'in_ote_bearish': in_ote_bear,
            'in_ote': in_ote_bull or in_ote_bear,
            'distance_to_eq': abs(current_price - eq) / range_size,
            'equilibrium': eq
        }

    def analyze(self, df, swing_highs, swing_lows):
        if not swing_highs or not swing_lows:
            return None

        recent_high = max(swing_highs[-3:], key=lambda x: x['price'])
        recent_low = min(swing_lows[-3:], key=lambda x: x['price'])

        zones = self.calculate_zones(recent_high['price'], recent_low['price'])
        if zones is None:
            return None

        current_price = df['close'].iloc[-1]
        position = self.get_price_position(current_price, zones)

        return {
            'zones': zones,
            'position': position,
            'current_price': current_price
        }
