import pandas as pd
import numpy as np
import time
import sys
from datetime import datetime
from engine.base_engine import BaseEngine
from engine.portfolio_manager import PortfolioManager
from engine.trailing_stop import TrailingStop
from engine.partial_tp import PartialTakeProfit
from core.brain import Brain
from utils.logger import get_logger
from colorama import Fore, Style

class BacktestEngine(BaseEngine):
    def __init__(self, config, all_data, ml_model=None):
        super().__init__(config)
        self.all_data = all_data
        self.initial_balance = config['backtest']['initial_balance']
        self.balance = self.initial_balance
        self.portfolio = PortfolioManager(config, self.initial_balance)
        self.brain = Brain(config, ml_model)
        self.trailing = TrailingStop(config)
        self.partial_tp = PartialTakeProfit(config)
        self.logger = get_logger("BacktestEngine")
        self.tp_levels = {}
        self.closed_trades = []
        self.open_trades = []

    def run(self):
        entry_tf = self.config['timeframes']['entry']
        symbols = self.config['symbols']

        all_timestamps = set()
        for symbol in symbols:
            if symbol in self.all_data and entry_tf in self.all_data[symbol]:
                df = self.all_data[symbol][entry_tf]
                if not df.empty:
                    all_timestamps.update(df.index.tolist())

        all_timestamps = sorted(all_timestamps)

        if not all_timestamps:
            self.logger.error("No data!")
            return {}

        total = len(all_timestamps)
        start_time = time.time()

        # ===== MAIN LOOP =====
        for step, timestamp in enumerate(all_timestamps):

            # --- 1. UPDATE UI (Progress Bar) ---
            self._update_progress(step, total, start_time)

            # --- 2. GET PRICES ---
            current_prices = {}
            for symbol in symbols:
                if symbol in self.all_data and entry_tf in self.all_data[symbol]:
                    df = self.all_data[symbol][entry_tf]
                    if timestamp in df.index:
                        current_prices[symbol] = float(df.loc[timestamp, 'close'])

            # --- 3. PROCESS ---

            # Trailing Stop
            for sym in list(self.portfolio.positions.keys()):
                if sym in current_prices:
                    pos = self.portfolio.positions[sym]
                    new_sl = self.trailing.update(pos, current_prices[sym])
                    pos['stop_loss'] = new_sl

            # Update Positions
            closed = self.portfolio.update_positions(current_prices, timestamp)
            for trade in closed:
                self.closed_trades.append(trade)
                if trade['symbol'] in self.tp_levels:
                    del self.tp_levels[trade['symbol']]

            # Generate Signals (every 5 steps)
            if step % 5 == 0 and len(self.portfolio.positions) < 5:
                sliced = self._slice_data(timestamp)
                result = self.brain.process_all_symbols(
                    sliced, self.portfolio.balance,
                    len(self.portfolio.positions), self.initial_balance
                )

                for signal in result.get('signals', []):
                    self.execute_trade(signal, timestamp)

        # End Loop
        print(f"\n\n{Fore.GREEN}✅ Analysis Complete! Calculating Stats...{Style.RESET_ALL}")
        return self.get_stats()

    def _update_progress(self, current, total, start_time):
        """چاپ وضعیت در ترمینال"""
        progress = (current + 1) / total
        bar_len = 30
        filled = int(bar_len * progress)
        bar = f"{Fore.GREEN}{'█' * filled}{Fore.WHITE}{'░' * (bar_len - filled)}{Style.RESET_ALL}"

        pct = progress * 100

        elapsed = time.time() - start_time
        eta = 0
        if progress > 0.01:
            eta = (elapsed / progress) - elapsed

        mins, secs = divmod(int(eta), 60)

        sys.stdout.write(
            f"\r{Fore.CYAN}⏳ Progress:{Style.RESET_ALL} [{bar}] {pct:.1f}% | "
            f"ETA: {mins:02d}:{secs:02d} | Trades: {len(self.closed_trades)}"
        )
        sys.stdout.flush()

    def _slice_data(self, timestamp):
        """برش داده تا timestamp مشخص"""
        sliced = {}
        for symbol in self.config['symbols']:
            if symbol not in self.all_data:
                continue
            sliced[symbol] = {}
            for tf, df in self.all_data[symbol].items():
                if not df.empty:
                    mask = df.index <= timestamp
                    sliced[symbol][tf] = df[mask].tail(200)
        return sliced

    def execute_trade(self, signal, timestamp=None):
        """اجرای سیگنال معاملاتی"""
        try:
            symbol = signal.get('symbol')
            direction = signal.get('direction')
            entry_price = signal.get('entry_price')
            stop_loss = signal.get('stop_loss')
            take_profit = signal.get('take_profit')
            size = signal.get('size', 0)

            if not all([symbol, direction, entry_price, size]):
                self.logger.warning(f"Invalid signal: {signal}")
                return None

            if symbol in self.portfolio.positions:
                self.logger.debug(f"Already in position for {symbol}")
                return None

            trade = {
                'symbol': symbol,
                'direction': direction,
                'entry_price': entry_price,
                'stop_loss': stop_loss,
                'take_profit': take_profit,
                'size': size,
                'entry_time': timestamp or pd.Timestamp.now(),
                'status': 'open'
            }

            success = self.portfolio.open_position(trade)
            if success:
                self.open_trades.append(trade)
                self.logger.info(
                    f"Trade opened: {symbol} {direction} | "
                    f"Entry: {entry_price:.4f} | SL: {stop_loss:.4f} | TP: {take_profit:.4f}"
                )
            return trade if success else None

        except Exception as e:
            self.logger.error(f"Error executing trade: {e}")
            return None

    def close_trade(self, trade, price, reason):
        """بستن یک معامله باز"""
        try:
            if trade["direction"] == "buy":
                pnl_percent = ((price - trade["entry_price"]) / trade["entry_price"]) * 100
                pnl_amount = (price - trade["entry_price"]) * trade["size"]
            else:
                pnl_percent = ((trade["entry_price"] - price) / trade["entry_price"]) * 100
                pnl_amount = (trade["entry_price"] - price) * trade["size"]

            self.balance += (trade["size"] * price) + pnl_amount

            closed_trade = {
                "symbol": trade["symbol"],
                "direction": trade["direction"],
                "entry_price": trade["entry_price"],
                "exit_price": price,
                "entry_time": trade.get("entry_time"),
                "exit_time": pd.Timestamp.now(),
                "size": trade["size"],
                "pnl_percent": pnl_percent,
                "pnl": pnl_amount,
                "reason": reason,
                "stop_loss": trade.get("stop_loss"),
                "take_profit": trade.get("take_profit")
            }

            self.closed_trades.append(closed_trade)

            if trade in self.open_trades:
                self.open_trades.remove(trade)

            self.logger.info(
                f"Trade closed: {trade['symbol']} {trade['direction']} | "
                f"PnL: ${pnl_amount:.2f} ({pnl_percent:.2f}%) | Reason: {reason}"
            )

            return closed_trade

        except Exception as e:
            self.logger.error(f"Error closing trade: {e}")
            return None

    def get_stats(self):
        """محاسبه آمار نهایی بک‌تست"""
        if not self.closed_trades:
            return {
                "Total Trades": 0,
                "Win Rate": "0.00%",
                "Total PnL": "$0.00",
                "Final Balance": f"${self.balance:.2f}",
                "Return": "0.00%"
            }

        total = len(self.closed_trades)
        winners = [t for t in self.closed_trades if t['pnl'] > 0]
        losers = [t for t in self.closed_trades if t['pnl'] <= 0]

        win_rate = (len(winners) / total * 100) if total > 0 else 0
        total_pnl = sum(t['pnl'] for t in self.closed_trades)
        total_return = ((self.balance - self.initial_balance) / self.initial_balance) * 100

        avg_win = np.mean([t['pnl'] for t in winners]) if winners else 0
        avg_loss = np.mean([t['pnl'] for t in losers]) if losers else 0
        profit_factor = (
            abs(sum(t['pnl'] for t in winners) / sum(t['pnl'] for t in losers))
            if losers and sum(t['pnl'] for t in losers) != 0 else float('inf')
        )

        return {
            "Total Trades": total,
            "Winners": len(winners),
            "Losers": len(losers),
            "Win Rate": f"{win_rate:.2f}%",
            "Total PnL": f"${total_pnl:.2f}",
            "Avg Win": f"${avg_win:.2f}",
            "Avg Loss": f"${avg_loss:.2f}",
            "Profit Factor": f"{profit_factor:.2f}",
            "Initial Balance": f"${self.initial_balance:.2f}",
            "Final Balance": f"${self.balance:.2f}",
            "Return": f"{total_return:.2f}%"
        }
