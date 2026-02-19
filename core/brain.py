import pandas as pd
from utils.logger import get_logger
from core.multi_timeframe import MultiTimeframeAnalyzer
from core.signal_generator import SignalGenerator
from core.risk_manager import RiskManager
from core.optimal_entry import OptimalEntry
from core.volume_profile import VolumeProfile


class Brain:
    def __init__(self, config, ml_model=None):
        self.config = config
        self.logger = get_logger("Brain")
        self.mtf_analyzer = MultiTimeframeAnalyzer(config)
        self.signal_gen = SignalGenerator(config)
        self.risk_mgr = RiskManager(config)
        self.ml_model = ml_model
        self.ote = OptimalEntry(config) if config.get('smc', {}).get('use_optimal_entry', True) else None

        self.vp_enabled = config.get('volume_profile', {}).get('enabled', True)
        self.volume_profile = VolumeProfile(config) if self.vp_enabled else None

        self.active_analysis = {}
        self.pending_signals = []

    def analyze_symbol(self, symbol, data_dict, current_price=None):
        if not data_dict:
            return None

        mtf_analysis = self.mtf_analyzer.analyze_all_timeframes(data_dict)
        self.active_analysis[symbol] = mtf_analysis

        if current_price is None:
            entry_tf = self.config['timeframes']['entry']
            if entry_tf in data_dict and not data_dict[entry_tf].empty:
                current_price = data_dict[entry_tf]['close'].iloc[-1]
            else:
                return None

        confluence = self.mtf_analyzer.get_confluence(mtf_analysis, current_price)

        vp_analysis = None
        if self.volume_profile:
            vp_analysis = self._run_volume_profile(data_dict, current_price, confluence)

        entry_tf = self.config['timeframes']['entry']
        entry_df = data_dict.get(entry_tf, pd.DataFrame())

        signal = self.signal_gen.generate_signal(
            symbol, confluence, entry_df, current_price, vp_analysis=vp_analysis
        )

        if signal and self.ote:
            entry_grade = self._grade_entry(signal, confluence, mtf_analysis)
            signal['entry_grade'] = entry_grade.get('grade', 'N/A')
            signal['entry_score'] = entry_grade.get('normalized', 0)

            if not entry_grade.get('tradeable', True):
                self.logger.debug(f"Entry grade too low for {symbol}: {entry_grade['grade']}")
                signal = None

        if signal and self.ml_model and self.config.get('ml', {}).get('enabled', False):
            signal = self._apply_ml_filter(signal, mtf_analysis, entry_df, confluence)

        return {
            'symbol': symbol,
            'analysis': mtf_analysis,
            'confluence': confluence,
            'signal': signal,
            'current_price': current_price,
            'volume_profile': vp_analysis
        }

    def _run_volume_profile(self, data_dict, current_price, confluence):
        try:
            mid_tf = self.config['timeframes'].get('mid', '1h')
            mid_df = data_dict.get(mid_tf, pd.DataFrame())

            if mid_df.empty or len(mid_df) < 20:
                entry_tf = self.config['timeframes']['entry']
                mid_df = data_dict.get(entry_tf, pd.DataFrame())

            if mid_df.empty or len(mid_df) < 20:
                return None

            vp = self.volume_profile.analyze(mid_df, current_price)

            if vp is None:
                return None

            modifier = vp.get('score_modifier', 0)
            if modifier != 0:
                old_score = confluence.get('score', 0)
                confluence['score'] = old_score + modifier
                confluence['vp_modifier'] = modifier

                if abs(modifier) >= 2.0:
                    self.logger.info(
                        f"VP: {vp['bias']} | POC:{vp['poc']['price']:.2f} | "
                        f"VAH:{vp['vah']:.2f} VAL:{vp['val']:.2f} | "
                        f"Delta:{vp.get('delta', {}).get('divergence', 'none')} | "
                        f"Modifier:{modifier:+.1f}"
                    )

            if vp.get('profile'):
                self._validate_obs_with_vp(confluence, vp['profile'])

            return vp

        except Exception as e:
            self.logger.warning(f"Volume Profile error: {e}")
            return None

    def _validate_obs_with_vp(self, confluence, profile):
        if not confluence.get('entry_zones'):
            return

        for zone in confluence['entry_zones']:
            if zone.get('type') in ('bullish_ob', 'bearish_ob'):
                old_quality = zone.get('quality', 0.5)
                new_quality = self.volume_profile.validate_order_block(zone, profile)
                zone['quality'] = new_quality
                zone['vp_validated'] = True
                if new_quality != old_quality:
                    zone['quality_change'] = new_quality - old_quality

    def process_all_symbols(self, all_data, balance, open_trades_count, initial_balance=None):
        results = []
        valid_signals = []

        for symbol in self.config['symbols']:
            if symbol not in all_data:
                continue

            result = self.analyze_symbol(symbol, all_data[symbol])
            if result:
                results.append(result)

                if result['signal']:
                    validated, reason = self.risk_mgr.validate_signal(
                        result['signal'], balance, open_trades_count, initial_balance
                    )
                    if validated:
                        valid_signals.append(validated)
                        open_trades_count += 1

                        vp_info = ""
                        if result.get('volume_profile'):
                            vp = result['volume_profile']
                            vp_info = f" VP:{vp['bias']}"

                        self.logger.info(
                            f"Signal: {symbol} {validated['direction']} "
                            f"Grade:{validated.get('entry_grade', '?')} "
                            f"RR:{validated['risk_reward']:.1f}{vp_info}"
                        )
                    else:
                        self.logger.debug(f"{symbol} rejected: {reason}")

        valid_signals.sort(key=lambda x: (
            x.get('entry_score', 0) * 0.4 +
            x.get('confluence_strength', 0) * 0.3 +
            x.get('ml_confidence', 0.5) * 0.3
        ), reverse=True)

        return {
            'results': results,
            'signals': valid_signals
        }

    def _grade_entry(self, signal, confluence, mtf_analysis):
        if not self.ote:
            return {'grade': 'B', 'normalized': 0.5, 'tradeable': True}

        components = confluence.get('components', {})

        higher = mtf_analysis.get('higher', {})
        components.setdefault('premium_discount', higher.get('premium_discount'))
        components.setdefault('wyckoff', higher.get('wyckoff'))

        lower = mtf_analysis.get('lower', {})
        components.setdefault('displacement', lower.get('displacement'))
        components.setdefault('liquidity_sweep', lower.get('liquidity_sweep'))

        relevant_obs = []
        for tf in ['higher', 'mid', 'lower']:
            td = mtf_analysis.get(tf, {})
            obs = td.get('order_blocks', {})
            if signal['direction'] == 'long':
                relevant_obs.extend(obs.get('bullish', [])[-3:])
            else:
                relevant_obs.extend(obs.get('bearish', [])[-3:])
        components['order_blocks'] = relevant_obs

        relevant_bbs = []
        for tf in ['mid', 'lower']:
            td = mtf_analysis.get(tf, {})
            bbd = td.get('breaker_blocks')
            if bbd:
                if signal['direction'] == 'long':
                    relevant_bbs.extend(bbd.get('bullish', []))
                else:
                    relevant_bbs.extend(bbd.get('bearish', []))
        components['breaker_blocks'] = relevant_bbs

        relevant_fvgs = []
        for tf in ['mid', 'lower']:
            td = mtf_analysis.get(tf, {})
            fvgd = td.get('fvg', {})
            if signal['direction'] == 'long':
                relevant_fvgs.extend([f for f in fvgd.get('bullish', []) if not f.get('filled')])
            else:
                relevant_fvgs.extend([f for f in fvgd.get('bearish', []) if not f.get('filled')])
        components['fvgs'] = relevant_fvgs

        kz = confluence.get('components', {}).get('kill_zone')
        components['kill_zone'] = kz

        return self.ote.score_entry(
            signal['entry_price'],
            signal['direction'],
            components
        )

    def _apply_ml_filter(self, signal, mtf_analysis, entry_df, confluence=None):
        try:
            features = self._extract_features(signal, mtf_analysis, entry_df, confluence)
            confidence = self.ml_model.predict_confidence(features)
            threshold = self.config.get('ml', {}).get('confidence_threshold', 0.65)

            signal['ml_confidence'] = confidence

            if confidence < threshold:
                self.logger.debug(
                    f"ML filtered: {signal['symbol']} conf={confidence:.2f} < {threshold}"
                )
                return None

            self.logger.debug(f"ML approved: {signal['symbol']} conf={confidence:.2f}")
            return signal
        except Exception as e:
            self.logger.warning(f"ML filter error: {e}")
            return signal

    def _extract_features(self, signal, mtf_analysis, entry_df, confluence=None):
        from utils.helpers import calculate_atr, calculate_rsi, get_session

        features = {}

        higher = mtf_analysis.get('higher', {})
        trend = higher.get('market_structure', {}).get('trend', 'neutral')
        features['trend_strength'] = 1.0 if trend in ('bullish', 'bearish') else 0.0

        obs = higher.get('order_blocks', {}).get('all', [])
        features['ob_quality'] = max([ob.get('quality', 0) for ob in obs[-3:]]) if obs else 0

        fvgs = higher.get('fvg', {}).get('all', [])
        features['fvg_size'] = max([f.get('size', 0) for f in fvgs[-3:]]) if fvgs else 0

        liq = higher.get('liquidity', {}).get('all_levels', [])
        if liq and signal:
            distances = [abs(l['price'] - signal['entry_price']) / (signal['entry_price'] + 1e-10) for l in liq]
            features['liquidity_distance'] = min(distances) if distances else 1.0
        else:
            features['liquidity_distance'] = 1.0

        if not entry_df.empty and len(entry_df) > 20:
            vol_avg = entry_df['volume'].rolling(20).mean().iloc[-1]
            features['volume_profile'] = entry_df['volume'].iloc[-1] / (vol_avg + 1e-10)
            atr = calculate_atr(entry_df)
            features['atr_ratio'] = atr.iloc[-1] / (atr.rolling(20).mean().iloc[-1] + 1e-10)
        else:
            features['volume_profile'] = 1.0
            features['atr_ratio'] = 1.0

        if not entry_df.empty:
            session = get_session(entry_df.index[-1])
            features['session_type'] = {'asian': 0, 'london': 1, 'newyork': 2, 'off': 3}.get(session, 3)
        else:
            features['session_type'] = 3

        if not entry_df.empty and len(entry_df) > 14:
            features['rsi_14'] = calculate_rsi(entry_df['close'], 14).iloc[-1] / 100
        else:
            features['rsi_14'] = 0.5

        if not entry_df.empty and len(entry_df) > 5:
            features['momentum_5'] = (entry_df['close'].iloc[-1] - entry_df['close'].iloc[-5]) / (
                        entry_df['close'].iloc[-5] + 1e-10)
        else:
            features['momentum_5'] = 0

        lower = mtf_analysis.get('lower', {})
        disp = lower.get('displacement')
        if disp and disp.get('last'):
            features['displacement_strength'] = disp['last'].get('strength', 0)
        else:
            features['displacement_strength'] = 0

        wyck = higher.get('wyckoff')
        if wyck and wyck.get('phase'):
            phase_map = {'accumulation': 1, 'markup': 2, 'distribution': -1, 'markdown': -2}
            features['wyckoff_phase'] = phase_map.get(wyck['phase'].get('phase', 'unknown'), 0)
        else:
            features['wyckoff_phase'] = 0

        pd_data = higher.get('premium_discount')
        if pd_data and pd_data.get('position'):
            features['premium_discount_zone'] = pd_data['position'].get('position_pct', 50) / 100
        else:
            features['premium_discount_zone'] = 0.5

        return features

    def record_trade_result(self, trade):
        self.risk_mgr.record_trade(trade)
