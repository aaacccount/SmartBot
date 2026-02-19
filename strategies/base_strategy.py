from abc import ABC, abstractmethod

class BaseStrategy(ABC):
    def __init__(self, config):
        self.config = config

    @abstractmethod
    def analyze(self, data):
        pass

    @abstractmethod
    def generate_signals(self, analysis, balance, open_trades):
        pass
