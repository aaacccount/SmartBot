import numpy as np
from utils.logger import get_logger


class RiskManager:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("RiskManager")
        self.max_risk = config['risk']['max_risk_per_trade']
        self.max_open_trades = config['risk']['max_open_trades']
        self.max_daily_loss = config['risk']['max_daily_loss']
        self.max_drawdown = config['risk']['max_drawdown']
        self.sizing_method = config['risk'].get('position_size_method', 'fixed')

        self.daily_pnl = 0.0
        self.peak_balance = 0.0
        self.trade_history = []

    def calculate_position_size(self, balance, entry_price, stop_loss, signal=None):
        risk_amount = balance * self.max_risk
        price_risk = abs(entry_price - stop_loss)

        if price_risk == 0:
            return 0

        if self.sizing_method == 'kelly' and len(self.trade_history) >= 20:
            wins = [t for t in self.trade_history[-50:] if t.get('pnl', 0) > 0]
            losses = [t for t in self.trade_history[-50:] if t.get('pnl', 0) <= 0]
            if wins and losses:
                win_rate = len(wins) / (len(wins) + len(losses))
                avg_win = np.mean([t['pnl'] for t in wins])
                avg_loss = abs(np.mean([t['pnl'] for t in losses]))
                if avg_loss > 0:
                    kelly = win_rate - ((1 - win_rate) / (avg_win / avg_loss))
                    kelly = max(0, min(kelly, 0.25))
                    risk_amount = balance * kelly
                    self.logger.debug(f"Kelly fraction: {kelly:.4f}")

        position_size = risk_amount / price_risk
        max_size = (balance * 0.5) / entry_price
        position_size = min(position_size, max_size)

        return position_size

    def can_open_trade(self, balance, open_trades_count, initial_balance=None):
        if open_trades_count >= self.max_open_trades:
            self.logger.warning(f"Max open trades reached ({self.max_open_trades})")
            return False, "Max open trades reached"

        if initial_balance:
            if self.peak_balance == 0:
                self.peak_balance = initial_balance
            self.peak_balance = max(self.peak_balance, balance)
            drawdown = (self.peak_balance - balance) / self.peak_balance
            if drawdown >= self.max_drawdown:
                self.logger.warning(f"Max drawdown reached: {drawdown:.2%}")
                return False, f"Max drawdown reached: {drawdown:.2%}"

        if initial_balance and self.daily_pnl < 0:
            daily_loss_pct = abs(self.daily_pnl) / initial_balance
            if daily_loss_pct >= self.max_daily_loss:
                self.logger.warning(f"Max daily loss reached: {daily_loss_pct:.2%}")
                return False, f"Max daily loss reached: {daily_loss_pct:.2%}"

        return True, "OK"

    def validate_signal(self, signal, balance, open_trades_count, initial_balance=None):
        can_trade, reason = self.can_open_trade(balance, open_trades_count, initial_balance)
        if not can_trade:
            return None, reason

        if signal['risk_reward'] < self.config['risk']['risk_reward_min']:
            return None, f"RR too low: {signal['risk_reward']:.2f}"

        position_size = self.calculate_position_size(
            balance, signal['entry_price'], signal['stop_loss'], signal
        )

        if position_size <= 0:
            return None, "Position size is 0"

        validated_signal = signal.copy()
        validated_signal['position_size'] = position_size
        validated_signal['risk_amount'] = abs(signal['entry_price'] - signal['stop_loss']) * position_size

        return validated_signal, "OK"

    def update_daily_pnl(self, pnl):
        self.daily_pnl += pnl

    def reset_daily(self):
        self.daily_pnl = 0.0

    def record_trade(self, trade):
        self.trade_history.append(trade)
