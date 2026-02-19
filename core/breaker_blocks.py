import numpy as np
from utils.logger import get_logger


class BreakerBlocks:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("BreakerBlocks")

    def find_breakers(self, df, order_blocks, bos_signals):
        breakers = []
        if not order_blocks or not bos_signals:
            return breakers

        for ob in order_blocks:
            ob_idx = ob['index']
            ob_type = ob['type']

            for bos in bos_signals:
                if bos['index'] <= ob_idx:
                    continue

                if ob_type == 'bullish_ob' and bos['direction'] == 'bearish':
                    if bos['price'] < ob['low']:
                        quality = ob.get('quality', 0.5) * 1.3
                        quality = min(quality, 1.0)

                        breaker = {
                            'index': ob_idx,
                            'break_index': bos['index'],
                            'timestamp': ob['timestamp'],
                            'break_timestamp': bos['timestamp'],
                            'high': ob['high'],
                            'low': ob['low'],
                            'mid': (ob['high'] + ob['low']) / 2,
                            'type': 'bearish_breaker',
                            'original_type': ob_type,
                            'quality': quality,
                            'tested': 0,
                            'mitigated': False
                        }
                        breakers.append(breaker)
                        break

                elif ob_type == 'bearish_ob' and bos['direction'] == 'bullish':
                    if bos['price'] > ob['high']:
                        quality = ob.get('quality', 0.5) * 1.3
                        quality = min(quality, 1.0)

                        breaker = {
                            'index': ob_idx,
                            'break_index': bos['index'],
                            'timestamp': ob['timestamp'],
                            'break_timestamp': bos['timestamp'],
                            'high': ob['high'],
                            'low': ob['low'],
                            'mid': (ob['high'] + ob['low']) / 2,
                            'type': 'bullish_breaker',
                            'original_type': ob_type,
                            'quality': quality,
                            'tested': 0,
                            'mitigated': False
                        }
                        breakers.append(breaker)
                        break

        return breakers

    def update_breakers(self, breakers, current_price):
        active = []
        for bb in breakers:
            if bb['mitigated']:
                continue

            if bb['type'] == 'bullish_breaker':
                if bb['low'] <= current_price <= bb['high']:
                    bb['tested'] += 1
                if current_price < bb['low']:
                    bb['mitigated'] = True
                    continue
            elif bb['type'] == 'bearish_breaker':
                if bb['low'] <= current_price <= bb['high']:
                    bb['tested'] += 1
                if current_price > bb['high']:
                    bb['mitigated'] = True
                    continue

            if bb['tested'] <= 3:
                active.append(bb)

        return active

    def get_nearest_breaker(self, breakers, current_price, direction):
        relevant = []
        for bb in breakers:
            if bb['mitigated']:
                continue
            if direction == 'long' and bb['type'] == 'bullish_breaker':
                if bb['high'] >= current_price >= bb['low']:
                    relevant.append(bb)
                elif bb['high'] < current_price:
                    relevant.append(bb)
            elif direction == 'short' and bb['type'] == 'bearish_breaker':
                if bb['low'] <= current_price <= bb['high']:
                    relevant.append(bb)
                elif bb['low'] > current_price:
                    relevant.append(bb)

        if relevant:
            return min(relevant, key=lambda x: abs(current_price - x['mid']))
        return None

    def analyze(self, df, order_blocks, bos_signals):
        all_obs = order_blocks.get('all', []) if isinstance(order_blocks, dict) else order_blocks
        breakers = self.find_breakers(df, all_obs, bos_signals)

        current_price = df['close'].iloc[-1] if not df.empty else 0
        active = self.update_breakers(breakers, current_price)

        bullish = [b for b in active if b['type'] == 'bullish_breaker']
        bearish = [b for b in active if b['type'] == 'bearish_breaker']

        return {
            'all': active,
            'bullish': bullish,
            'bearish': bearish,
            'at_breaker': any(b['low'] <= current_price <= b['high'] for b in active)
        }
