import numpy as np
from utils.logger import get_logger


class PortfolioManager:
    def __init__(self, config, initial_balance):
        self.config = config
        self.logger = get_logger("Portfolio")
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.positions = {}
        self.max_positions = config['risk']['max_open_trades']
        self.max_per_symbol = 1

    def can_open_position(self, symbol):
        if len(self.positions) >= self.max_positions:
            return False
        if symbol in self.positions:
            return False
        return True

    def open_position(self, symbol, direction, entry_price, size, stop_loss, take_profit, timestamp=None):
        if not self.can_open_position(symbol):
            return None

        cost = entry_price * size * self.config['backtest'].get('commission', 0.001)
        self.balance -= cost

        position = {
            'symbol': symbol,
            'direction': direction,
            'entry_price': entry_price,
            'size': size,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'entry_time': timestamp,
            'cost': cost,
            'unrealized_pnl': 0
        }

        self.positions[symbol] = position
        self.logger.info(f"Opened {direction} position: {symbol} @ {entry_price:.2f}, size: {size:.6f}")
        return position

    def close_position(self, symbol, exit_price, reason="manual", timestamp=None):
        if symbol not in self.positions:
            return None

        pos = self.positions[symbol]
        commission = exit_price * pos['size'] * self.config['backtest'].get('commission', 0.001)
        slippage = exit_price * self.config['backtest'].get('slippage', 0.0005)

        if pos['direction'] == 'long':
            pnl = (exit_price - pos['entry_price']) * pos['size'] - commission - slippage * pos['size']
        else:
            pnl = (pos['entry_price'] - exit_price) * pos['size'] - commission - slippage * pos['size']

        self.balance += pnl

        trade = {
            'symbol': symbol,
            'direction': pos['direction'],
            'entry_price': pos['entry_price'],
            'exit_price': exit_price,
            'size': pos['size'],
            'pnl': pnl,
            'pnl_pct': (pnl / (pos['entry_price'] * pos['size'])) * 100,
            'entry_time': pos['entry_time'],
            'exit_time': timestamp,
            'reason': reason,
            'commission': commission + pos['cost']
        }

        del self.positions[symbol]
        self.logger.info(
            f"Closed {pos['direction']} {symbol} @ {exit_price:.2f} | PnL: ${pnl:.2f} | Reason: {reason}"
        )
        return trade

    def update_positions(self, prices, timestamp=None):
        closed_trades = []
        for symbol in list(self.positions.keys()):
            if symbol not in prices:
                continue

            pos = self.positions[symbol]
            current_price = prices[symbol]

            if pos['direction'] == 'long':
                pos['unrealized_pnl'] = (current_price - pos['entry_price']) * pos['size']

                if current_price <= pos['stop_loss']:
                    trade = self.close_position(symbol, pos['stop_loss'], "stop_loss", timestamp)
                    if trade:
                        closed_trades.append(trade)
                elif current_price >= pos['take_profit']:
                    trade = self.close_position(symbol, pos['take_profit'], "take_profit", timestamp)
                    if trade:
                        closed_trades.append(trade)

            elif pos['direction'] == 'short':
                pos['unrealized_pnl'] = (pos['entry_price'] - current_price) * pos['size']

                if current_price >= pos['stop_loss']:
                    trade = self.close_position(symbol, pos['stop_loss'], "stop_loss", timestamp)
                    if trade:
                        closed_trades.append(trade)
                elif current_price <= pos['take_profit']:
                    trade = self.close_position(symbol, pos['take_profit'], "take_profit", timestamp)
                    if trade:
                        closed_trades.append(trade)

        return closed_trades

    def get_equity(self):
        unrealized = sum(pos.get('unrealized_pnl', 0) for pos in self.positions.values())
        return self.balance + unrealized

    def get_portfolio_summary(self):
        return {
            'balance': self.balance,
            'equity': self.get_equity(),
            'open_positions': len(self.positions),
            'positions': dict(self.positions)
        }
