"""
🥇 First Touch Strategy - Hybrid Logic
تشخیص هوشمند:
- اگر OB روی 4H بود => شرط نرم‌تر (چون سطح کلیده)
- اگر OB روی تایم کوچیک بود => شرط سخت (فقط First Touch)
"""
from strategies.base_strategy import BaseStrategy
from utils.logger import get_logger

class FirstTouchStrategy(BaseStrategy):
    def __init__(self, config, brain):
        super().__init__(config)
        self.brain = brain
        self.logger = get_logger("FirstTouch")
        
        # وزن‌دهی سایز
        self.grade_size_multiplier = {
            'A+': 1.5, 'A': 1.3, 'B+': 1.1,
            'B': 1.0, 'C': 0.7
        }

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
            signal = result.get('signal')
            if not signal: continue
            
            # === بررسی منبع سیگنال ===
            # آیا این سیگنال از تحلیل 4H اومده؟
            is_htf_signal = self._check_if_htf(signal, result.get('analysis', {}))
            
            # === قوانین ورود ===
            passed = False
            
            if is_htf_signal:
                # 🟢 حالت 1: سطح 4 ساعته (Supply/Demand کلیدی)
                # شرط: کافیه OB تازه باشه (Fresh)، حتما لازم نیست اولین تاچ باشه
                if signal.get('ob_fresh', False):
                    passed = True
                    self.logger.info(f"✅ HTF Level: {symbol} - Soft Entry Allowed")
            else:
                # 🔴 حالت 2: سطح تایم پایین (مثلا 15m)
                # شرط: حتما باید First Touch باشه
                if signal.get('strategy') == 'first_touch' and signal.get('tested', 0) == 0:
                    passed = True
                    self.logger.info(f"✅ LTF Setup: {symbol} - Strict First Touch OK")

            if passed:
                validated, reason = self.brain.risk_mgr.validate_signal(
                    signal, balance, open_trades
                )
                
                if validated:
                    grade = signal.get('ob_grade', 'B')
                    validated['size_multiplier'] = self.grade_size_multiplier.get(grade, 1.0)
                    signals.append(validated)
                    open_trades += 1
                    
        return signals

    def _check_if_htf(self, signal, analysis):
        """
        چک میکنه آیا سیگنال از یک OB روی تایم‌فریم 4H یا بالاتر اومده
        """
        # بررسی کامپوننت‌های تحلیل
        htf_ob = False
        
        # روش 1: چک کردن متادیتای سیگنال (اگر Brain زده باشه)
        if signal.get('ob_timeframe') in ['4h', '1d']:
            return True
            
        # روش 2: چک کردن تحلیل MTF
        higher_tf = analysis.get('higher', {})
        obs = higher_tf.get('order_blocks', {}).get('all', [])
        
        entry_price = signal.get('entry_price', 0)
        
        for ob in obs:
            # آیا قیمت ورود ما داخل رنج OB های 4H هست؟
            if ob['low'] <= entry_price <= ob['high']:
                if not ob.get('mitigated', False):
                    htf_ob = True
                    break
                    
        return htf_ob
