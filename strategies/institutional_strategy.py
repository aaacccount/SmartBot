"""
🏛️ Institutional Strategy - Market Adaptive
- Trend Market: صبر برای BOS (تایید)
- Range Market: ورود روی First Touch (سریع)
"""
from strategies.base_strategy import BaseStrategy
from utils.logger import get_logger

class InstitutionalStrategy(BaseStrategy):
    def __init__(self, config, brain):
        super().__init__(config)
        self.brain = brain
        self.logger = get_logger("Institutional")

    def analyze(self, data):
        results = {}
        for symbol in self.config['symbols']:
            if symbol in data:
                res = self.brain.analyze_symbol(symbol, data[symbol])
                if res:
                    results[symbol] = res
        return results

    def generate_signals(self, analysis, balance=10000, open_trades=0):
        signals = []
        
        for symbol, result in analysis.items():
            mtf = result.get('analysis', {})
            current_price = result.get('current_price', 0)
            
            # === ۱. تشخیص وضعیت بازار (Regime) ===
            regime = self._detect_regime(mtf)
            
            # === ۲. استراتژی بر اساس وضعیت ===
            signal = None
            
            if regime == 'trending':
                # 🟢 ترند: سفت‌گیر (صبر برای BOS)
                signal = self._trend_logic(mtf, current_price)
                
            elif regime == 'ranging':
                # 🟡 رنج: نرم‌گیر (First Touch سریع)
                signal = self._range_logic(mtf, current_price)

            if signal:
                validated, reason = self.brain.risk_mgr.validate_signal(
                    signal, balance, open_trades
                )
                if validated:
                    validated['strategy'] = f'institutional_{regime}'
                    signals.append(validated)
                    open_trades += 1
                    self.logger.info(f"🎯 Signal: {symbol} | Mode: {regime.upper()}")
                    
        return signals

    def _detect_regime(self, mtf):
        """
        تشخیص ترند یا رنج از روی 4H
        """
        # 1. چک کردن ADX یا Bollinger Width (اگه داشته باشیم)
        # 2. چک کردن ساختار (Structure)
        htf_struct = mtf.get('higher', {}).get('market_structure', {})
        trend = htf_struct.get('trend', 'neutral')
        
        # اگه ترند قوی نیست => رنجه
        if trend in ['strong_bullish', 'strong_bearish']:
            return 'trending'
        
        # اگه تعداد سویینگ‌ها زیاده (High/Lowهای ریز زیاد داره) => رنجه
        swings = htf_struct.get('swing_points', [])
        if len(swings) > 10: # شرط ساده
            return 'ranging'
            
        return 'ranging' # پیش‌فرض رنج

    def _trend_logic(self, mtf, price):
        """
        ترند: فقط با BOS وارد شو
        """
        # ... (کد قبلی که BOS چک میکرد)
        return None # فعلا خالی

    def _range_logic(self, mtf, price):
        """
        رنج: فقط روی First Touch لبه‌ها
        """
        # پیدا کردن OB در لبه‌های 4H
        htf_obs = mtf.get('higher', {}).get('order_blocks', {}).get('all', [])
        ltf_struct = mtf.get('lower', {}).get('market_structure', {})
        
        for ob in htf_obs:
            if ob.get('mitigated'): continue
            
            # آیا قیمت دقیقا لمس کرده؟
            in_zone = (ob['low'] <= price <= ob['high'])
            if not in_zone: continue
            
            # شرط ورود در رنج: فقط کافیه OB تازه باشه (Fresh)
            # نیازی به BOS نیست
            if ob.get('tested', 0) == 0: # First Touch
                direction = 'long' if ob['type'] == 'bullish_ob' else 'short'
                
                return {
                    'symbol': mtf.get('symbol', '?'),
                    'direction': direction,
                    'entry_price': price,
                    'stop_loss': ob['low'] if direction == 'long' else ob['high'],
                    # ... بقیه داده‌ها
                }
        return None

    def _check_ltf_bos(self, mtf, trend):
        # این تابع فعلا لازم نیست چون رنج رو هندل کردیم
        pass
