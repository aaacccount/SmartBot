import numpy as np
from utils.logger import get_logger


class OptimalEntry:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("OptimalEntry")

    def score_entry(self, current_price, direction, components):
        score = 0
        max_score = 21
        reasons = []

        pd_data = components.get('premium_discount')
        if pd_data and pd_data.get('position'):
            pos = pd_data['position']
            if direction == 'long':
                if pos['zone'] == 'deep_discount':
                    score += 3
                    reasons.append("Deep discount zone (+3)")
                elif pos['zone'] == 'discount':
                    score += 2
                    reasons.append("Discount zone (+2)")
                if pos.get('in_ote_bullish'):
                    score += 2
                    reasons.append("In bullish OTE (+2)")
            elif direction == 'short':
                if pos['zone'] == 'deep_premium':
                    score += 3
                    reasons.append("Deep premium zone (+3)")
                elif pos['zone'] == 'premium':
                    score += 2
                    reasons.append("Premium zone (+2)")
                if pos.get('in_ote_bearish'):
                    score += 2
                    reasons.append("In bearish OTE (+2)")

        obs = components.get('order_blocks', [])
        for ob in obs[-5:]:
            if ob['low'] <= current_price <= ob['high']:
                q = ob.get('quality', 0.5) * 2
                score += q
                reasons.append(f"At Order Block (+{q:.1f})")
                break

        breakers = components.get('breaker_blocks', [])
        for bb in breakers[-3:]:
            if bb['low'] <= current_price <= bb['high']:
                q = bb.get('quality', 0.5) * 2.5
                score += q
                reasons.append(f"At Breaker Block (+{q:.1f})")
                break

        fvgs = components.get('fvgs', [])
        for fvg in fvgs[-5:]:
            if not fvg.get('filled', True) and fvg['low'] <= current_price <= fvg['high']:
                score += 1.5
                reasons.append("At unfilled FVG (+1.5)")
                break

        sweep = components.get('liquidity_sweep')
        if sweep and sweep.get('last_sweep'):
            ls = sweep['last_sweep']
            if ((direction == 'long' and ls['direction'] == 'bullish') or
                (direction == 'short' and ls['direction'] == 'bearish')):
                score += 2
                reasons.append(f"After liquidity sweep (+2)")

        displacement = components.get('displacement')
        if displacement and displacement.get('last'):
            d = displacement['last']
            if d['direction'] == ('bullish' if direction == 'long' else 'bearish'):
                score += d['strength'] * 1.5
                reasons.append(f"Displacement confirmed (+{d['strength'] * 1.5:.1f})")

        kz = components.get('kill_zone')
        if kz:
            if kz.get('weight', 0) >= 0.9:
                score += 1
                reasons.append(f"Prime kill zone (+1)")
            elif kz.get('weight', 0) < 0.3:
                score -= 1
                reasons.append(f"Off hours (-1)")

        # Volume Profile
        vp = components.get('volume_profile')
        if vp:
            # At POC = strong level
            poc = vp.get('poc', {})
            if poc:
                poc_dist = abs(current_price - poc.get('price', 0)) / (current_price + 1e-10)
                if poc_dist < 0.003:
                    score += 2
                    reasons.append("At VP POC (+2)")

            # At VAH/VAL
            vah = vp.get('vah', 0)
            val_price = vp.get('val', 0)
            if direction == 'long' and val_price:
                val_dist = abs(current_price - val_price) / (current_price + 1e-10)
                if val_dist < 0.005:
                    score += 1.5
                    reasons.append("At Value Area Low (+1.5)")
            elif direction == 'short' and vah:
                vah_dist = abs(current_price - vah) / (current_price + 1e-10)
                if vah_dist < 0.005:
                    score += 1.5
                    reasons.append("At Value Area High (+1.5)")

            # Institutional activity
            inst = vp.get('institutional')
            if inst and inst.get('dominant_direction') != 'neutral':
                if inst['dominant_direction'] == ('bullish' if direction == 'long' else 'bearish'):
                    score += 1
                    reasons.append("Institutional confirmation (+1)")

            # Delta confirmation
            delta = vp.get('delta')
            if delta and delta.get('divergence') != 'none':
                if ((direction == 'long' and delta['divergence'] == 'bullish') or
                    (direction == 'short' and delta['divergence'] == 'bearish')):
                    score += 1.5
                    reasons.append(f"VP delta {delta['divergence']} (+1.5)")

        wyckoff = components.get('wyckoff')
        if wyckoff and wyckoff.get('phase'):
            wp = wyckoff['phase']
            if direction == 'long' and wp.get('bias') == 'bullish':
                score += 1
                reasons.append("Wyckoff bullish phase (+1)")
            elif direction == 'short' and wp.get('bias') == 'bearish':
                score += 1
                reasons.append("Wyckoff bearish phase (+1)")

        normalized = min(max(score / max_score, 0), 1.0)

        if normalized >= 0.8:
            grade = 'A+'
        elif normalized >= 0.65:
            grade = 'A'
        elif normalized >= 0.5:
            grade = 'B'
        elif normalized >= 0.35:
            grade = 'C'
        else:
            grade = 'D'

        return {
            'score': score,
            'max_score': max_score,
            'normalized': normalized,
            'grade': grade,
            'reasons': reasons,
            'tradeable': grade in ('A+', 'A', 'B')
        }
