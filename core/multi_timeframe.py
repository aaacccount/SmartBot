import pandas as pd
from utils.logger import get_logger
from core.market_structure import MarketStructure
from core.order_blocks import OrderBlocks
from core.liquidity import Liquidity
from core.fvg import FairValueGap
from core.premium_discount import PremiumDiscount
from core.kill_zones import KillZones
from core.liquidity_sweep import LiquiditySweep
from core.displacement import Displacement
from core.breaker_blocks import BreakerBlocks
from core.inducement import Inducement
from core.wyckoff import WyckoffAnalyzer
from core.optimal_entry import OptimalEntry


class MultiTimeframeAnalyzer:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("MTFAnalyzer")

        self.ms = MarketStructure(config)
        self.ob = OrderBlocks(config)
        self.liq = Liquidity(config)
        self.fvg = FairValueGap(config)

        smc_cfg = config.get('smc', {})
        self.pd = PremiumDiscount(config) if smc_cfg.get('use_premium_discount', True) else None
        self.kz = KillZones(config) if smc_cfg.get('use_kill_zones', True) else None
        self.sweep = LiquiditySweep(config) if smc_cfg.get('use_liquidity_sweep', True) else None
        self.disp = Displacement(config) if smc_cfg.get('use_displacement', True) else None
        self.bb = BreakerBlocks(config) if smc_cfg.get('use_breaker_blocks', True) else None
        self.ind = Inducement(config) if smc_cfg.get('use_inducement', True) else None
        self.wyck = WyckoffAnalyzer(config) if smc_cfg.get('use_wyckoff', True) else None
        self.ote = OptimalEntry(config) if smc_cfg.get('use_optimal_entry', True) else None

        self.tf_hierarchy = {
            'higher': config['timeframes']['higher'],
            'mid': config['timeframes']['mid'],
            'lower': config['timeframes']['lower'],
            'entry': config['timeframes']['entry']
        }

    def _empty_analysis(self, tf_name):
        return {
            'timeframe': tf_name,
            'market_structure': {'trend': 'neutral', 'swing_points': [], 'bos': [],
                                 'choch': [], 'swing_highs': [], 'swing_lows': []},
            'order_blocks': {'bullish': [], 'bearish': [], 'all': []},
            'liquidity': {'buy_side': [], 'sell_side': [], 'voids': [], 'all_levels': []},
            'fvg': {'bullish': [], 'bearish': [], 'all': []},
            'premium_discount': None,
            'displacement': None,
            'breaker_blocks': None,
            'inducement': None,
            'wyckoff': None,
            'liquidity_sweep': None
        }

    def analyze_single_tf(self, df, tf_name):
        if df.empty or len(df) < 30:
            return self._empty_analysis(tf_name)

        ms_result = self.ms.analyze(df)
        ob_result = self.ob.find_all(df, ms_result.get('bos'))
        liq_result = self.liq.analyze(df)
        fvg_result = self.fvg.find_all(df)

        result = {
            'timeframe': tf_name,
            'market_structure': ms_result,
            'order_blocks': ob_result,
            'liquidity': liq_result,
            'fvg': fvg_result,
        }

        swing_highs = ms_result.get('swing_highs', [])
        swing_lows = ms_result.get('swing_lows', [])
        swing_points = ms_result.get('swing_points', [])
        bos = ms_result.get('bos', [])

        if self.pd and swing_highs and swing_lows:
            result['premium_discount'] = self.pd.analyze(df, swing_highs, swing_lows)
        else:
            result['premium_discount'] = None

        if self.disp:
            result['displacement'] = self.disp.analyze(df)
        else:
            result['displacement'] = None

        if self.bb:
            result['breaker_blocks'] = self.bb.analyze(df, ob_result, bos)
        else:
            result['breaker_blocks'] = None

        if self.ind and swing_points:
            result['inducement'] = self.ind.analyze(df, swing_points)
        else:
            result['inducement'] = None

        if self.wyck:
            result['wyckoff'] = self.wyck.analyze(df, swing_highs, swing_lows)
        else:
            result['wyckoff'] = None

        if self.sweep:
            all_levels = liq_result.get('all_levels', [])
            result['liquidity_sweep'] = self.sweep.analyze(df, all_levels, swing_points)
        else:
            result['liquidity_sweep'] = None

        return result

    def analyze_all_timeframes(self, data_dict):
        analysis = {}
        for tf_role, tf_name in self.tf_hierarchy.items():
            if tf_name in data_dict and not data_dict[tf_name].empty:
                analysis[tf_role] = self.analyze_single_tf(data_dict[tf_name], tf_name)
                trend = analysis[tf_role]['market_structure']['trend']
                self.logger.debug(f"{tf_role} ({tf_name}): trend={trend}")
            else:
                analysis[tf_role] = self._empty_analysis(tf_name)
        return analysis

    def get_confluence(self, mtf_analysis, current_price):
        confluence = {
            'direction': 'neutral',
            'strength': 0,
            'score': 0,
            'reasons': [],
            'entry_zones': [],
            'components': {}
        }

        higher = mtf_analysis.get('higher', {})
        mid = mtf_analysis.get('mid', {})
        lower = mtf_analysis.get('lower', {})
        entry = mtf_analysis.get('entry', {})

        score = 0
        reasons = []

        # === 1. Higher TF Trend (weight: 3) ===
        ht = higher.get('market_structure', {}).get('trend', 'neutral')
        if ht == 'bullish':
            score += 3
            reasons.append("HTF bullish trend (+3)")
        elif ht == 'bearish':
            score -= 3
            reasons.append("HTF bearish trend (-3)")

        # === 2. Mid TF Trend (weight: 2) ===
        mt = mid.get('market_structure', {}).get('trend', 'neutral')
        if mt == 'bullish':
            score += 2
            reasons.append("MTF bullish trend (+2)")
        elif mt == 'bearish':
            score -= 2
            reasons.append("MTF bearish trend (-2)")

        # === 3. Lower TF BOS (weight: 1.5) ===
        lower_bos = lower.get('market_structure', {}).get('bos', [])
        if lower_bos:
            last = lower_bos[-1]
            if last['direction'] == 'bullish':
                score += 1.5
                reasons.append("LTF bullish BOS (+1.5)")
            else:
                score -= 1.5
                reasons.append("LTF bearish BOS (-1.5)")

        # === 4. CHoCH (weight: 2) ===
        for tf_name, tf_data in [('lower', lower), ('entry', entry)]:
            choch = tf_data.get('market_structure', {}).get('choch', [])
            if choch:
                last = choch[-1]
                if last['direction'] == 'bullish':
                    score += 2
                    reasons.append(f"{tf_name} bullish CHoCH (+2)")
                else:
                    score -= 2
                    reasons.append(f"{tf_name} bearish CHoCH (-2)")
                break

        # === 5. Order Block Proximity (weight: 2) ===
        for tf_name, tf_data in [('higher', higher), ('mid', mid), ('lower', lower)]:
            for ob in tf_data.get('order_blocks', {}).get('bullish', [])[-3:]:
                if ob['low'] <= current_price <= ob['high']:
                    q = ob.get('quality', 0.5)
                    score += 2 * q
                    reasons.append(f"{tf_name} bullish OB (+{2 * q:.1f})")
                    confluence['entry_zones'].append({
                        'type': 'bullish_ob', 'high': ob['high'], 'low': ob['low'],
                        'timeframe': tf_name, 'quality': q
                    })
            for ob in tf_data.get('order_blocks', {}).get('bearish', [])[-3:]:
                if ob['low'] <= current_price <= ob['high']:
                    q = ob.get('quality', 0.5)
                    score -= 2 * q
                    reasons.append(f"{tf_name} bearish OB (-{2 * q:.1f})")
                    confluence['entry_zones'].append({
                        'type': 'bearish_ob', 'high': ob['high'], 'low': ob['low'],
                        'timeframe': tf_name, 'quality': q
                    })

        # === 6. FVG (weight: 1) ===
        for tf_name, tf_data in [('mid', mid), ('lower', lower)]:
            for fvg in tf_data.get('fvg', {}).get('bullish', [])[-3:]:
                if not fvg.get('filled') and fvg['low'] <= current_price <= fvg['high']:
                    score += 1
                    reasons.append(f"{tf_name} bullish FVG (+1)")
            for fvg in tf_data.get('fvg', {}).get('bearish', [])[-3:]:
                if not fvg.get('filled') and fvg['low'] <= current_price <= fvg['high']:
                    score -= 1
                    reasons.append(f"{tf_name} bearish FVG (-1)")

        # === 7. Premium/Discount (weight: 2) ===
        pd_data = higher.get('premium_discount')
        if pd_data and pd_data.get('position'):
            pos = pd_data['position']
            pd_score = pos.get('score', 0)
            score += pd_score * 0.7
            if pd_score != 0:
                reasons.append(f"PD zone {pos['zone']} ({pd_score * 0.7:+.1f})")
            if pos.get('in_ote'):
                if score > 0:
                    score += 1.5
                    reasons.append("In bullish OTE (+1.5)")
                elif score < 0:
                    score -= 1.5
                    reasons.append("In bearish OTE (-1.5)")
            confluence['components']['premium_discount'] = pd_data

        # === 8. Displacement (weight: 1.5) ===
        for tf_name, tf_data in [('lower', lower), ('entry', entry)]:
            disp = tf_data.get('displacement')
            if disp and disp.get('last'):
                d = disp['last']
                if d['direction'] == 'bullish':
                    score += d['strength'] * 1.5
                    reasons.append(f"{tf_name} bullish displacement (+{d['strength'] * 1.5:.1f})")
                else:
                    score -= d['strength'] * 1.5
                    reasons.append(f"{tf_name} bearish displacement (-{d['strength'] * 1.5:.1f})")
                confluence['components']['displacement'] = disp
                break

        # === 9. Breaker Blocks (weight: 2) ===
        for tf_name, tf_data in [('mid', mid), ('lower', lower)]:
            bb_data = tf_data.get('breaker_blocks')
            if bb_data:
                for bb in bb_data.get('bullish', []):
                    if bb['low'] <= current_price <= bb['high']:
                        score += 2 * bb.get('quality', 0.5)
                        reasons.append(f"{tf_name} bullish breaker (+{2 * bb.get('quality', 0.5):.1f})")
                for bb in bb_data.get('bearish', []):
                    if bb['low'] <= current_price <= bb['high']:
                        score -= 2 * bb.get('quality', 0.5)
                        reasons.append(f"{tf_name} bearish breaker (-{2 * bb.get('quality', 0.5):.1f})")

        # === 10. Liquidity Sweep (weight: 2.5) ===
        for tf_name, tf_data in [('lower', lower), ('entry', entry)]:
            sweep = tf_data.get('liquidity_sweep')
            if sweep and sweep.get('has_recent_sweep'):
                ls = sweep['last_sweep']
                if ls:
                    if ls['direction'] == 'bullish':
                        score += 2.5 * ls.get('strength', 0.5)
                        reasons.append(f"Sell-side swept ({tf_name}) (+{2.5 * ls.get('strength', 0.5):.1f})")
                    else:
                        score -= 2.5 * ls.get('strength', 0.5)
                        reasons.append(f"Buy-side swept ({tf_name}) (-{2.5 * ls.get('strength', 0.5):.1f})")
                    confluence['components']['liquidity_sweep'] = sweep
                    break

        # === 11. Wyckoff (weight: 1) ===
        wyck_data = higher.get('wyckoff')
        if wyck_data and wyck_data.get('phase'):
            wp = wyck_data['phase']
            if wp.get('bias') == 'bullish' and wp.get('confidence', 0) > 0.5:
                score += 1
                reasons.append(f"Wyckoff {wp['phase']} (+1)")
            elif wp.get('bias') == 'bearish' and wp.get('confidence', 0) > 0.5:
                score -= 1
                reasons.append(f"Wyckoff {wp['phase']} (-1)")
            confluence['components']['wyckoff'] = wyck_data

        # === 12. Kill Zone Check ===
        if self.kz and entry.get('timeframe'):
            entry_df_idx = None
            for tf_data in [entry]:
                ms = tf_data.get('market_structure', {})
                sp = ms.get('swing_points', [])
                if sp:
                    entry_df_idx = sp[-1].get('timestamp')
                    break

            if entry_df_idx:
                kz_result = self.kz.get_session_bias(entry_df_idx)
                confluence['components']['kill_zone'] = kz_result
                if not kz_result.get('tradeable', True):
                    score *= 0.5
                    reasons.append("Outside kill zone (score halved)")

        # === Direction ===
        if score >= 3:
            confluence['direction'] = 'long'
        elif score <= -3:
            confluence['direction'] = 'short'
        else:
            confluence['direction'] = 'neutral'

        confluence['score'] = score
        confluence['strength'] = min(abs(score) / 12.0, 1.0)
        confluence['reasons'] = reasons

        return confluence
