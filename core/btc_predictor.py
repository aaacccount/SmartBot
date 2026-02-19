"""
🔮 Advanced BTC Predictor
ترکیب Volume Profile + Order Block + Trend + ML
"""
import pandas as pd
import numpy as np
from utils.logger import get_logger
from utils.helpers import calculate_atr, calculate_ema

class BTCPredictor:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("BTCPredictor")

    def analyze(self, df_4h, df_1h, vp_analysis, ob_analysis, ml_model=None):
        """
        تحلیل کامل بیت‌کوین برای پیش‌بینی سناریوها
        """
        current_price = df_1h['close'].iloc[-1]
        atr = calculate_atr(df_1h, 14).iloc[-1]

        result = {
            'symbol': 'BTC/USDT',
            'current_price': current_price,
            'trend': self._detect_trend(df_4h),
            'vp': vp_analysis,
            'nearest_ob': self._find_nearest_ob(ob_analysis, current_price),
            'prediction': None
        }

        # === Logic: ترکیب داده‌ها ===
        
        # سناریوی صعودی (Bullish)
        bullish_score = 0
        triggers = []
        
        # 1. قیمت نزدیک VAL یا POC هست؟
        val = vp_analysis.get('val', 0)
        poc = vp_analysis.get('poc', {}).get('price', 0)
        
        dist_to_val = abs(current_price - val) / current_price if val > 0 else 1
        if dist_to_val < 0.01: # کمتر از ۱ درصد فاصله
            bullish_score += 3
            triggers.append("Price at Value Area Low (VAL)")
            
        dist_to_poc = abs(current_price - poc) / current_price if poc > 0 else 1
        if dist_to_poc < 0.01:
            bullish_score += 2
            triggers.append("Price at POC")

        # 2. آیا OB صعودی نزدیک اونجا هست؟
        nearest_ob = result['nearest_ob']
        if nearest_ob and nearest_ob['type'] == 'bullish_ob':
            if nearest_ob['fresh']:
                bullish_score += 3
                triggers.append(f"Fresh Bullish OB (Grade {nearest_ob.get('grade', '?')})")

        # 3. ترند کلی چطوره؟
        if result['trend'] == 'bullish':
            bullish_score += 2
            triggers.append("Macro Trend is UP")
            
        # 4. نظر ML
        if ml_model:
            # Feature extraction & prediction (simplified)
            # features = self._extract_features(df_1h)
            # ml_pred = ml_model.predict_confidence(features)
            # if ml_pred > 0.6: bullish_score += 1
            pass

        # === ساخت پیش‌بینی نهایی ===
        if bullish_score >= 5:
            result['prediction'] = {
                'bias': 'BULLISH',
                'confidence': min(bullish_score / 10, 1.0),
                'action': 'WAIT_FOR_REACTION',
                'entry_zone': {
                    'optimal': val if val < current_price else nearest_ob['low'],
                    'stop': (val - atr) if val > 0 else current_price * 0.98
                },
                'triggers': triggers
            }
        elif bullish_score <= 2:
            result['prediction'] = {
                'bias': 'BEARISH',
                'confidence': 1 - (bullish_score / 10),
                'action': 'WAIT_FOR_BREAKDOWN',
                'triggers': ['Weak Support', 'Bearish Structure']
            }
        else:
            result['prediction'] = {
                'bias': 'NEUTRAL',
                'confidence': 0.5,
                'action': 'WAIT'
            }

        return result

    def _detect_trend(self, df):
        if df.empty: return 'unknown'
        ema50 = calculate_ema(df['close'], 50).iloc[-1]
        ema200 = calculate_ema(df['close'], 200).iloc[-1]
        if ema50 > ema200: return 'bullish'
        return 'bearish'

    def _find_nearest_ob(self, ob_analysis, price):
        # پیدا کردن نزدیک‌ترین OB فعال
        all_obs = ob_analysis.get('all', [])
        active_obs = [ob for ob in all_obs if not ob['mitigated']]
        if not active_obs: return None
        
        nearest = min(active_obs, key=lambda x: min(abs(x['high']-price), abs(x['low']-price)))
        return nearest
