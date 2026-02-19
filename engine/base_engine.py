from abc import ABC, abstractmethod
import numpy as np
from utils.logger import get_logger


class BaseEngine(ABC):
    def __init__(self, config):
        self.config = config
        self.logger = get_logger(self.__class__.__name__)
        self.balance = 0
        self.initial_balance = 0
        self.open_trades = []
        self.closed_trades = []
        self.equity_history = []

    @abstractmethod
    def run(self):
        pass

    @abstractmethod
    def execute_trade(self, signal):
        pass

    @abstractmethod
    def close_trade(self, trade, price, reason):
        pass

    def get_stats(self):
        if not self.closed_trades:
            return {
                'Total Trades': 0,
                'Win Rate': '0%',
                'Total PnL': '$0.00',
                'Max Drawdown': '0%',
                'Final Balance': f'${self.balance:.2f}'
            }

        wins = [t for t in self.closed_trades if t.get('pnl', 0) > 0]
        losses = [t for t in self.closed_trades if t.get('pnl', 0) <= 0]
        total_pnl = sum(t.get('pnl', 0) for t in self.closed_trades)
        win_rate = len(wins) / len(self.closed_trades) * 100

        avg_win = np.mean([t['pnl'] for t in wins]) if wins else 0
        avg_loss = np.mean([t['pnl'] for t in losses]) if losses else 0

        equity_vals = [e['equity'] for e in self.equity_history] if self.equity_history else [self.initial_balance]
        max_dd = 0
        peak = equity_vals[0]
        for eq in equity_vals:
            peak = max(peak, eq)
            dd = (peak - eq) / peak if peak > 0 else 0
            max_dd = max(max_dd, dd)

        pf = abs(sum(t['pnl'] for t in wins)) / abs(
            sum(t['pnl'] for t in losses)) if losses and sum(t['pnl'] for t in losses) != 0 else float('inf')
        total_return = (self.balance - self.initial_balance) / self.initial_balance * 100

        pnls = [t.get('pnl', 0) for t in self.closed_trades]
        sharpe = 0
        if len(pnls) > 1:
            std = np.std(pnls)
            if std > 0:
                sharpe = (np.mean(pnls) / std) * np.sqrt(252)

        return {
            'Total Trades': len(self.closed_trades),
            'Wins': len(wins),
            'Losses': len(losses),
            'Win Rate': f'{win_rate:.1f}%',
            'Total PnL': f'${total_pnl:.2f}',
            'Total Return': f'{total_return:.2f}%',
            'Avg Win': f'${avg_win:.2f}',
            'Avg Loss': f'${avg_loss:.2f}',
            'Profit Factor': f'{pf:.2f}',
            'Max Drawdown': f'{max_dd:.2%}',
            'Sharpe Ratio': f'{sharpe:.2f}',
            'Final Balance': f'${self.balance:.2f}',
            'Initial Balance': f'${self.initial_balance:.2f}'
        }
