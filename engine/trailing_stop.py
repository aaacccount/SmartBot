from utils.logger import get_logger
from utils.helpers import calculate_atr


class TrailingStop:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("TrailingStop")
        ts_config = config.get('trailing_stop', {})
        self.method = ts_config.get('method', 'atr')
        self.atr_mult = ts_config.get('atr_multiplier', 2.0)
        self.be_trigger = ts_config.get('breakeven_trigger', 0.01)
        self.enabled = ts_config.get('enabled', True)

    def atr_trailing(self, position, current_price, df):
        if len(df) < 15:
            return position['stop_loss']

        atr = calculate_atr(df).iloc[-1]
        if atr == 0 or atr != atr:
            return position['stop_loss']

        trail_distance = atr * self.atr_mult

        if position['direction'] == 'long':
            new_sl = current_price - trail_distance
            return max(new_sl, position['stop_loss'])
        else:
            new_sl = current_price + trail_distance
            return min(new_sl, position['stop_loss'])

    def breakeven_check(self, position, current_price):
        entry = position['entry_price']

        if position['direction'] == 'long':
            profit_pct = (current_price - entry) / entry
            if profit_pct >= self.be_trigger and position['stop_loss'] < entry:
                return entry * 1.001
        else:
            profit_pct = (entry - current_price) / entry
            if profit_pct >= self.be_trigger and position['stop_loss'] > entry:
                return entry * 0.999

        return position['stop_loss']

    def structure_trailing(self, position, current_price, swing_points):
        if not swing_points:
            return position['stop_loss']

        if position['direction'] == 'long':
            valid_lows = [p for p in swing_points
                         if p['type'] == 'swing_low' and p['price'] < current_price
                         and p['price'] > position['stop_loss']]
            if valid_lows:
                best = max(valid_lows, key=lambda x: x['price'])
                return best['price'] * 0.998
        else:
            valid_highs = [p for p in swing_points
                          if p['type'] == 'swing_high' and p['price'] > current_price
                          and p['price'] < position['stop_loss']]
            if valid_highs:
                best = min(valid_highs, key=lambda x: x['price'])
                return best['price'] * 1.002

        return position['stop_loss']

    def update(self, position, current_price, df=None, swing_points=None):
        if not self.enabled:
            return position['stop_loss']

        candidates = [position['stop_loss']]

        be_sl = self.breakeven_check(position, current_price)
        candidates.append(be_sl)

        if self.method in ('atr', 'hybrid') and df is not None and len(df) > 15:
            atr_sl = self.atr_trailing(position, current_price, df)
            candidates.append(atr_sl)

        if self.method in ('structure', 'hybrid') and swing_points:
            struct_sl = self.structure_trailing(position, current_price, swing_points)
            candidates.append(struct_sl)

        if position['direction'] == 'long':
            new_sl = max(candidates)
            new_sl = max(new_sl, position['stop_loss'])
        else:
            new_sl = min(candidates)
            new_sl = min(new_sl, position['stop_loss'])

        if new_sl != position['stop_loss']:
            self.logger.debug(
                f"Trail {position.get('symbol', '?')}: "
                f"{position['stop_loss']:.4f} -> {new_sl:.4f}"
            )

        return new_sl
