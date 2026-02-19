import pandas as pd
import numpy as np
from utils.logger import get_logger
from utils.helpers import calculate_atr


class SignalGenerator:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("SignalGenerator")
        self.min_rr = config.get('risk', {}).get('risk_reward_min', 2.0)

    def generate_signal(self, symbol, confluence, entry_df, current_price, vp_analysis=None):
        if confluence['direction'] == 'neutral':
            return None

        if confluence['strength'] < 0.3:
            return None

        atr = calculate_atr(entry_df).iloc[-1] if len(entry_df) > 14 else 0
        if atr == 0:
            return None

        vp_sl_adjustment = 0
        vp_tp_boost = 1.0

        if vp_analysis:
            sr = vp_analysis.get('support_resistance', {})
            vp_sl_adjustment, vp_tp_boost = self._get_vp_adjustments(
                confluence['direction'], current_price, sr, vp_analysis, atr
            )

        if confluence['direction'] == 'long':
            stop_loss = current_price - (atr * 1.5)

            if vp_sl_adjustment > 0:
                vp_stop = current_price - vp_sl_adjustment
                if vp_stop > stop_loss:
                    stop_loss = vp_stop - atr * 0.1

            take_profit = current_price + (atr * 1.5 * self.min_rr * vp_tp_boost)

            for zone in confluence.get('entry_zones', []):
                if zone.get('type') == 'bullish_ob':
                    stop_loss = min(stop_loss, zone['low'] - atr * 0.2)

            risk = current_price - stop_loss
            reward = take_profit - current_price
            rr_ratio = reward / risk if risk > 0 else 0

            if rr_ratio < self.min_rr:
                take_profit = current_price + (risk * self.min_rr)
                rr_ratio = self.min_rr

        elif confluence['direction'] == 'short':
            stop_loss = current_price + (atr * 1.5)

            if vp_sl_adjustment > 0:
                vp_stop = current_price + vp_sl_adjustment
                if vp_stop < stop_loss:
                    stop_loss = vp_stop + atr * 0.1

            take_profit = current_price - (atr * 1.5 * self.min_rr * vp_tp_boost)

            for zone in confluence.get('entry_zones', []):
                if zone.get('type') == 'bearish_ob':
                    stop_loss = max(stop_loss, zone['high'] + atr * 0.2)

            risk = stop_loss - current_price
            reward = current_price - take_profit
            rr_ratio = reward / risk if risk > 0 else 0

            if rr_ratio < self.min_rr:
                take_profit = current_price - (risk * self.min_rr)
                rr_ratio = self.min_rr

        signal = {
            'symbol': symbol,
            'direction': confluence['direction'],
            'entry_price': current_price,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'risk_reward': rr_ratio,
            'confluence_score': confluence['score'],
            'confluence_strength': confluence['strength'],
            'reasons': confluence['reasons'],
            'atr': atr,
            'timestamp': entry_df.index[-1] if len(entry_df) > 0 else None
        }

        if vp_analysis:
            signal['vp_bias'] = vp_analysis.get('bias', 'unknown')
            signal['vp_position'] = vp_analysis.get('price_position', 'unknown')
            signal['vp_poc'] = vp_analysis.get('poc', {}).get('price', 0)
            signal['vp_modifier'] = vp_analysis.get('score_modifier', 0)

            delta = vp_analysis.get('delta', {})
            if delta:
                signal['vp_divergence'] = delta.get('divergence', 'none')

        self.logger.info(
            f"Signal: {symbol} {confluence['direction'].upper()} "
            f"@ {current_price:.2f} | SL: {stop_loss:.2f} | TP: {take_profit:.2f} | RR: {rr_ratio:.2f}"
            + (f" | VP:{signal.get('vp_bias', '')}" if vp_analysis else "")
        )

        return signal

    def _get_vp_adjustments(self, direction, current_price, sr, vp_analysis, atr):
        sl_adjustment = 0
        tp_boost = 1.0

        try:
            if direction == 'long':
                nearest_sup = sr.get('nearest_support')
                if nearest_sup and nearest_sup['price'] < current_price:
                    distance = current_price - nearest_sup['price']
                    if distance < atr * 3:
                        sl_adjustment = distance

                lvn_count = vp_analysis.get('lvn_count', 0)
                if lvn_count > 0:
                    tp_boost = 1.0 + min(lvn_count * 0.05, 0.2)

                nearest_res = sr.get('nearest_resistance')
                if nearest_res and nearest_res['price'] > current_price:
                    potential_reward = nearest_res['price'] - current_price
                    if potential_reward > atr * self.min_rr:
                        tp_boost = max(tp_boost, potential_reward / (atr * 1.5 * self.min_rr))
                        tp_boost = min(tp_boost, 1.5)

            elif direction == 'short':
                nearest_res = sr.get('nearest_resistance')
                if nearest_res and nearest_res['price'] > current_price:
                    distance = nearest_res['price'] - current_price
                    if distance < atr * 3:
                        sl_adjustment = distance

                lvn_count = vp_analysis.get('lvn_count', 0)
                if lvn_count > 0:
                    tp_boost = 1.0 + min(lvn_count * 0.05, 0.2)

                nearest_sup = sr.get('nearest_support')
                if nearest_sup and nearest_sup['price'] < current_price:
                    potential_reward = current_price - nearest_sup['price']
                    if potential_reward > atr * self.min_rr:
                        tp_boost = max(tp_boost, potential_reward / (atr * 1.5 * self.min_rr))
                        tp_boost = min(tp_boost, 1.5)

        except Exception as e:
            self.logger.warning(f"VP adjustment error: {e}")

        return sl_adjustment, tp_boost
