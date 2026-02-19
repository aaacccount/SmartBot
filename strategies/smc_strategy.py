from strategies.base_strategy import BaseStrategy
from utils.logger import get_logger

class SMCStrategy(BaseStrategy):
    def __init__(self, config, brain):
        super().__init__(config)
        self.brain = brain
        self.logger = get_logger("SMCStrategy")

    def analyze(self, data):
        results = {}
        for symbol in self.config['symbols']:
            if symbol in data:
                result = self.brain.analyze_symbol(symbol, data[symbol])
                if result:
                    results[symbol] = result
        return results

    def generate_signals(self, analysis, balance=10000, open_trades=0):
        signals = []
        for symbol, result in analysis.items():
            if result.get('signal'):
                validated, reason = self.brain.risk_mgr.validate_signal(
                    result['signal'], balance, open_trades
                )
                if validated:
                    signals.append(validated)
                    open_trades += 1
        return signals
