import numpy as np
import pandas as pd
from utils.helpers import calculate_atr, calculate_rsi, calculate_ema, get_session
from utils.logger import get_logger


class FeatureEngineer:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("FeatureEng")

    def extract_all_features(self, df, mtf_analysis=None, signal=None, components=None):
        features = {}

        if mtf_analysis:
            features.update(self._smc_features(mtf_analysis, df))

        features.update(self._technical_features(df))
        features.update(self._statistical_features(df))
        features.update(self._time_features(df))
        features.update(self._volume_features(df))
        features.update(self._momentum_features(df))
        features.update(self._candle_features(df))

        if components:
            features.update(self._component_features(components, df))

        for k, v in features.items():
            if v != v or v == float('inf') or v == float('-inf'):
                features[k] = 0.0

        return features

    def _smc_features(self, mtf_analysis, df):
        f = {}
        current_price = df['close'].iloc[-1] if not df.empty else 0

        for tf_name in ['higher', 'mid', 'lower', 'entry']:
            tfdata = mtf_analysis.get(tf_name, {})
            ms = tfdata.get('market_structure', {})

            trend = ms.get('trend', 'neutral')
            f[f'{tf_name}_trend'] = {'bullish': 1, 'bearish': -1, 'neutral': 0}.get(trend, 0)

            bos = ms.get('bos', [])
            f[f'{tf_name}_bos_count'] = len(bos[-10:])
            if bos:
                last = bos[-1]
                f[f'{tf_name}_last_bos_dir'] = 1 if last['direction'] == 'bullish' else -1
                f[f'{tf_name}_bos_distance'] = abs(
                    current_price - last.get('price', current_price)) / (current_price + 1e-10)
                bull_bos = len([b for b in bos[-10:] if b['direction'] == 'bullish'])
                bear_bos = len([b for b in bos[-10:] if b['direction'] == 'bearish'])
                f[f'{tf_name}_bos_ratio'] = (bull_bos - bear_bos) / (len(bos[-10:]) + 1e-10)
            else:
                f[f'{tf_name}_last_bos_dir'] = 0
                f[f'{tf_name}_bos_distance'] = 1
                f[f'{tf_name}_bos_ratio'] = 0

            choch = ms.get('choch', [])
            f[f'{tf_name}_choch_count'] = len(choch[-5:])
            if choch:
                f[f'{tf_name}_last_choch_dir'] = 1 if choch[-1]['direction'] == 'bullish' else -1
            else:
                f[f'{tf_name}_last_choch_dir'] = 0

            obs = tfdata.get('order_blocks', {})
            bull_obs = obs.get('bullish', [])
            bear_obs = obs.get('bearish', [])
            f[f'{tf_name}_bull_ob_count'] = len(bull_obs[-5:])
            f[f'{tf_name}_bear_ob_count'] = len(bear_obs[-5:])

            if bull_obs and current_price > 0:
                nearest = min(bull_obs[-5:], key=lambda x: abs(current_price - (x['high'] + x['low']) / 2))
                f[f'{tf_name}_bull_ob_dist'] = abs(current_price - nearest['low']) / (current_price + 1e-10)
                f[f'{tf_name}_bull_ob_quality'] = nearest.get('quality', 0.5)
            else:
                f[f'{tf_name}_bull_ob_dist'] = 1
                f[f'{tf_name}_bull_ob_quality'] = 0

            if bear_obs and current_price > 0:
                nearest = min(bear_obs[-5:], key=lambda x: abs(current_price - (x['high'] + x['low']) / 2))
                f[f'{tf_name}_bear_ob_dist'] = abs(current_price - nearest['high']) / (current_price + 1e-10)
                f[f'{tf_name}_bear_ob_quality'] = nearest.get('quality', 0.5)
            else:
                f[f'{tf_name}_bear_ob_dist'] = 1
                f[f'{tf_name}_bear_ob_quality'] = 0

            fvgs = tfdata.get('fvg', {})
            f[f'{tf_name}_bull_fvg'] = len(fvgs.get('bullish', [])[-5:])
            f[f'{tf_name}_bear_fvg'] = len(fvgs.get('bearish', [])[-5:])

        return f

    def _technical_features(self, df):
        f = {}
        if len(df) < 55:
            keys = ['rsi_14', 'rsi_7', 'rsi_21', 'ema_cross_20_50',
                     'ema_cross_9_21', 'price_vs_ema20', 'price_vs_ema50',
                     'price_vs_ema200', 'atr_14', 'atr_ratio', 'bb_position',
                     'bb_width']
            return {k: 0.0 for k in keys}

        close = df['close']
        f['rsi_14'] = calculate_rsi(close, 14).iloc[-1] / 100
        f['rsi_7'] = calculate_rsi(close, 7).iloc[-1] / 100
        f['rsi_21'] = calculate_rsi(close, 21).iloc[-1] / 100

        ema9 = calculate_ema(close, 9)
        ema20 = calculate_ema(close, 20)
        ema21 = calculate_ema(close, 21)
        ema50 = calculate_ema(close, 50)

        f['ema_cross_20_50'] = 1 if ema20.iloc[-1] > ema50.iloc[-1] else -1
        f['ema_cross_9_21'] = 1 if ema9.iloc[-1] > ema21.iloc[-1] else -1
        f['price_vs_ema20'] = (close.iloc[-1] - ema20.iloc[-1]) / (ema20.iloc[-1] + 1e-10)
        f['price_vs_ema50'] = (close.iloc[-1] - ema50.iloc[-1]) / (ema50.iloc[-1] + 1e-10)

        if len(close) >= 200:
            ema200 = calculate_ema(close, 200)
            f['price_vs_ema200'] = (close.iloc[-1] - ema200.iloc[-1]) / (ema200.iloc[-1] + 1e-10)
        else:
            f['price_vs_ema200'] = 0

        atr = calculate_atr(df, 14)
        f['atr_14'] = atr.iloc[-1] / (close.iloc[-1] + 1e-10)
        atr_avg = atr.rolling(50).mean().iloc[-1]
        f['atr_ratio'] = atr.iloc[-1] / (atr_avg + 1e-10)

        bb_mid = close.rolling(20).mean().iloc[-1]
        bb_std = close.rolling(20).std().iloc[-1]
        if bb_std > 0:
            f['bb_position'] = (close.iloc[-1] - (bb_mid - 2 * bb_std)) / (4 * bb_std + 1e-10)
            f['bb_width'] = (4 * bb_std) / (bb_mid + 1e-10)
        else:
            f['bb_position'] = 0.5
            f['bb_width'] = 0

        return f

    def _statistical_features(self, df):
        f = {}
        if len(df) < 55:
            return {'volatility_20': 0, 'volatility_5': 0, 'vol_change': 0,
                    'skewness': 0, 'kurtosis': 0, 'hurst': 0.5, 'autocorr_1': 0, 'autocorr_5': 0}

        returns = df['close'].pct_change().dropna()
        f['volatility_20'] = returns.tail(20).std()
        f['volatility_5'] = returns.tail(5).std()
        f['vol_change'] = (f['volatility_5'] - f['volatility_20']) / (f['volatility_20'] + 1e-10)
        f['skewness'] = returns.tail(50).skew()
        f['kurtosis'] = returns.tail(50).kurtosis()
        f['autocorr_1'] = returns.tail(50).autocorr(1) if len(returns) > 50 else 0
        f['autocorr_5'] = returns.tail(50).autocorr(5) if len(returns) > 55 else 0

        try:
            vals = returns.tail(100).values
            lags = range(2, min(20, len(vals) // 4))
            if len(lags) > 2:
                tau = []
                for lag in lags:
                    diff = vals[lag:] - vals[:-lag]
                    tau.append(np.sqrt(np.std(diff)))
                if all(t > 0 for t in tau):
                    reg = np.polyfit(np.log(list(lags)), np.log(tau), 1)
                    f['hurst'] = max(0, min(1, reg[0]))
                else:
                    f['hurst'] = 0.5
            else:
                f['hurst'] = 0.5
        except:
            f['hurst'] = 0.5

        return f

    def _time_features(self, df):
        f = {}
        if df.empty:
            return {'hour_sin': 0, 'hour_cos': 0, 'day_sin': 0, 'day_cos': 0,
                    'session': 0, 'is_killzone': 0, 'is_weekend': 0}

        ts = df.index[-1]
        hour = ts.hour
        day = ts.dayofweek

        f['hour_sin'] = np.sin(2 * np.pi * hour / 24)
        f['hour_cos'] = np.cos(2 * np.pi * hour / 24)
        f['day_sin'] = np.sin(2 * np.pi * day / 7)
        f['day_cos'] = np.cos(2 * np.pi * day / 7)
        f['session'] = {'asian': 0, 'london': 1, 'newyork': 2, 'off': 3}.get(get_session(ts), 3)
        f['is_killzone'] = 1 if (7 <= hour <= 10 or 12 <= hour <= 15) else 0
        f['is_weekend'] = 1 if day >= 5 else 0

        return f

    def _volume_features(self, df):
        f = {}
        if len(df) < 25:
            return {'vol_ratio': 1, 'vol_ratio_5': 1, 'vol_trend': 0, 'vol_spike': 0,
                    'obv_trend': 0, 'vwap_dist': 0, 'vol_price_corr': 0}

        vol = df['volume']
        close = df['close']

        vol_avg_20 = vol.rolling(20).mean().iloc[-1]
        vol_avg_5 = vol.tail(5).mean()
        f['vol_ratio'] = vol.iloc[-1] / (vol_avg_20 + 1e-10)
        f['vol_ratio_5'] = vol_avg_5 / (vol_avg_20 + 1e-10)
        f['vol_trend'] = (vol_avg_5 - vol_avg_20) / (vol_avg_20 + 1e-10)
        f['vol_spike'] = 1 if f['vol_ratio'] > 2.5 else 0

        obv = (np.sign(close.diff()) * vol).cumsum()
        obv_ema = obv.ewm(span=20).mean()
        f['obv_trend'] = 1 if obv.iloc[-1] > obv_ema.iloc[-1] else -1

        typical = (df['high'] + df['low'] + close) / 3
        vwap = (typical * vol).cumsum() / (vol.cumsum() + 1e-10)
        f['vwap_dist'] = (close.iloc[-1] - vwap.iloc[-1]) / (vwap.iloc[-1] + 1e-10)

        f['vol_price_corr'] = close.tail(20).corr(vol.tail(20))
        if f['vol_price_corr'] != f['vol_price_corr']:
            f['vol_price_corr'] = 0

        return f

    def _momentum_features(self, df):
        f = {}
        if len(df) < 30:
            return {'mom_3': 0, 'mom_5': 0, 'mom_10': 0, 'mom_20': 0,
                    'roc_14': 0, 'macd_hist': 0, 'macd_signal': 0,
                    'stoch_k': 0.5, 'stoch_d': 0.5, 'adx': 0}

        close = df['close']

        for p in [3, 5, 10, 20]:
            if len(close) > p:
                f[f'mom_{p}'] = (close.iloc[-1] - close.iloc[-p]) / (close.iloc[-p] + 1e-10)
            else:
                f[f'mom_{p}'] = 0

        f['roc_14'] = (close.iloc[-1] - close.iloc[-14]) / (close.iloc[-14] + 1e-10) if len(close) > 14 else 0

        ema12 = calculate_ema(close, 12)
        ema26 = calculate_ema(close, 26)
        macd = ema12 - ema26
        signal = calculate_ema(macd, 9)
        f['macd_hist'] = (macd.iloc[-1] - signal.iloc[-1]) / (close.iloc[-1] + 1e-10)
        f['macd_signal'] = 1 if macd.iloc[-1] > signal.iloc[-1] else -1

        low14 = df['low'].rolling(14).min().iloc[-1]
        high14 = df['high'].rolling(14).max().iloc[-1]
        denom = high14 - low14
        if denom > 0:
            f['stoch_k'] = (close.iloc[-1] - low14) / denom
        else:
            f['stoch_k'] = 0.5
        f['stoch_d'] = f['stoch_k']

        try:
            plus_dm = df['high'].diff().clip(lower=0)
            minus_dm = (-df['low'].diff()).clip(lower=0)
            atr = calculate_atr(df, 14)
            plus_di = 100 * (plus_dm.rolling(14).mean() / (atr + 1e-10))
            minus_di = 100 * (minus_dm.rolling(14).mean() / (atr + 1e-10))
            dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di + 1e-10)
            f['adx'] = dx.rolling(14).mean().iloc[-1] / 100
            if f['adx'] != f['adx']:
                f['adx'] = 0
        except:
            f['adx'] = 0

        return f

    def _candle_features(self, df):
        f = {}
        if len(df) < 5:
            return {'body_ratio': 0, 'upper_wick': 0, 'lower_wick': 0,
                    'is_doji': 0, 'is_hammer': 0, 'is_engulfing': 0, 'candle_direction': 0}

        o = df['open'].iloc[-1]
        h = df['high'].iloc[-1]
        l = df['low'].iloc[-1]
        c = df['close'].iloc[-1]
        rng = h - l
        body = abs(c - o)

        if rng > 0:
            f['body_ratio'] = body / rng
            f['upper_wick'] = (h - max(o, c)) / rng
            f['lower_wick'] = (min(o, c) - l) / rng
        else:
            f['body_ratio'] = 0
            f['upper_wick'] = 0
            f['lower_wick'] = 0

        f['is_doji'] = 1 if f['body_ratio'] < 0.1 else 0
        f['is_hammer'] = 1 if (f['lower_wick'] > 0.6 and f['body_ratio'] < 0.3) else 0

        prev_body = abs(df['close'].iloc[-2] - df['open'].iloc[-2])
        f['is_engulfing'] = 1 if body > prev_body * 1.3 else 0
        f['candle_direction'] = 1 if c > o else -1

        return f

    def _component_features(self, components, df):
        f = {}
        current_price = df['close'].iloc[-1] if not df.empty else 0

        pd_data = components.get('premium_discount')
        if pd_data and pd_data.get('position'):
            pos = pd_data['position']
            f['pd_zone_score'] = pos.get('score', 0)
            f['pd_position_pct'] = pos.get('position_pct', 50) / 100
            f['pd_in_ote'] = 1 if pos.get('in_ote', False) else 0
            f['pd_eq_distance'] = pos.get('distance_to_eq', 0.5)
        else:
            f['pd_zone_score'] = 0
            f['pd_position_pct'] = 0.5
            f['pd_in_ote'] = 0
            f['pd_eq_distance'] = 0.5

        disp = components.get('displacement')
        if disp and disp.get('last'):
            d = disp['last']
            f['displacement_strength'] = d.get('strength', 0)
            f['displacement_dir'] = 1 if d['direction'] == 'bullish' else -1
        else:
            f['displacement_strength'] = 0
            f['displacement_dir'] = 0

        wyckoff = components.get('wyckoff')
        if wyckoff and wyckoff.get('phase'):
            wp = wyckoff['phase']
            phase_map = {
                'accumulation': 1, 'markup': 2, 'distribution': -1,
                'markdown': -2, 'ranging': 0, 'consolidation': 0,
                'transition': 0, 'unknown': 0
            }
            f['wyckoff_phase'] = phase_map.get(wp.get('phase', 'unknown'), 0)
            f['wyckoff_confidence'] = wp.get('confidence', 0)
        else:
            f['wyckoff_phase'] = 0
            f['wyckoff_confidence'] = 0

        kz = components.get('kill_zone')
        if kz:
            f['kz_weight'] = kz.get('weight', 0)
        else:
            f['kz_weight'] = 0

        sweep = components.get('liquidity_sweep')
        if sweep:
            f['has_recent_sweep'] = 1 if sweep.get('has_recent_sweep', False) else 0
            f['has_recent_hunt'] = 1 if sweep.get('has_recent_hunt', False) else 0
            ls = sweep.get('last_sweep')
            if ls:
                f['sweep_strength'] = ls.get('strength', 0)
                f['sweep_dir'] = 1 if ls['direction'] == 'bullish' else -1
            else:
                f['sweep_strength'] = 0
                f['sweep_dir'] = 0
        else:
            f['has_recent_sweep'] = 0
            f['has_recent_hunt'] = 0
            f['sweep_strength'] = 0
            f['sweep_dir'] = 0

        # Volume Profile features
        vp = components.get('volume_profile')
        if vp:
            poc = vp.get('poc', {})
            if poc and current_price > 0:
                f['vp_poc_distance'] = abs(current_price - poc.get('price', current_price)) / current_price
            else:
                f['vp_poc_distance'] = 0.5

            f['vp_position'] = {'above_va': 1, 'upper_va': 0.5, 'lower_va': -0.5, 'below_va': -1}.get(
                vp.get('price_position', 'lower_va'), 0)
            f['vp_va_width'] = vp.get('va_width_pct', 0) / 100
            f['vp_skew'] = vp.get('volume_skew', 0)
            f['vp_hvn_count'] = vp.get('hvn_count', 0)
            f['vp_lvn_count'] = vp.get('lvn_count', 0)

            delta = vp.get('delta')
            if delta:
                f['vp_cum_delta'] = 1 if delta.get('delta_trend') == 'bullish' else -1
                f['vp_divergence'] = {'none': 0, 'bullish': 1, 'bearish': -1}.get(
                    delta.get('divergence', 'none'), 0)
            else:
                f['vp_cum_delta'] = 0
                f['vp_divergence'] = 0

            inst = vp.get('institutional')
            if inst:
                f['vp_institutional'] = {'neutral': 0, 'bullish': 1, 'bearish': -1}.get(
                    inst.get('dominant_direction', 'neutral'), 0)
                f['vp_inst_count'] = inst.get('institutional_count', 0)
            else:
                f['vp_institutional'] = 0
                f['vp_inst_count'] = 0

            poc_mig = vp.get('poc_migration', 'stable')
            f['vp_poc_migration'] = {'stable': 0, 'migrating_up': 1, 'migrating_down': -1}.get(poc_mig, 0)
        else:
            f['vp_poc_distance'] = 0.5
            f['vp_position'] = 0
            f['vp_va_width'] = 0
            f['vp_skew'] = 0
            f['vp_hvn_count'] = 0
            f['vp_lvn_count'] = 0
            f['vp_cum_delta'] = 0
            f['vp_divergence'] = 0
            f['vp_institutional'] = 0
            f['vp_inst_count'] = 0
            f['vp_poc_migration'] = 0

        return f