import time
from datetime import datetime
from engine.base_engine import BaseEngine
from engine.portfolio_manager import PortfolioManager
from engine.trailing_stop import TrailingStop
from engine.partial_tp import PartialTakeProfit
from engine.correlation_filter import CorrelationFilter
from engine.performance_tracker import PerformanceTracker
from core.brain import Brain
from data.data_manager import DataManager
from data.data_storage import DataStorage
from utils.logger import get_logger
from utils.dashboard import Dashboard
from utils.notifier import Notifier
import pandas as pd


class PaperEngine(BaseEngine):
    def __init__(self, config, ml_model=None):
        super().__init__(config)
        self.initial_balance = config['paper_trading']['initial_balance']
        self.balance = self.initial_balance
        self.portfolio = PortfolioManager(config, self.initial_balance)
        self.brain = Brain(config, ml_model)
        self.data_manager = DataManager(config)
        self.storage = DataStorage()
        self.trailing = TrailingStop(config)
        self.partial_tp = PartialTakeProfit(config)
        self.corr_filter = CorrelationFilter(config)
        self.perf_tracker = PerformanceTracker(config)
        self.dashboard = Dashboard()
        self.notifier = Notifier(config)
        self.data_source = config['paper_trading'].get('data_source', 'online')
        self.update_interval = config['paper_trading'].get('update_interval', 60)
        self.is_running = False
        self.tp_levels = {}
        self.logger = get_logger("PaperEngine")

    def run(self):
        self.logger.info("=" * 60)
        self.logger.info("  📝 PAPER TRADING ENGINE V2")
        self.logger.info(f"  Source: {self.data_source}")
        self.logger.info("=" * 60)

        self.is_running = True

        if self.data_source == "saved":
            self._run_saved()
        else:
            self._run_online()

    def _run_online(self):
        cycle = 0

        all_data = self.data_manager.get_all_data(source="online", limit=200)
        mid_tf = self.config['timeframes']['mid']
        self.corr_filter.calculate_correlations(all_data, mid_tf)

        while self.is_running:
            try:
                cycle += 1
                all_data = self.data_manager.get_all_data(source="online", limit=200)

                current_prices = {}
                entry_tf = self.config['timeframes']['entry']
                for sym in self.config['symbols']:
                    if sym in all_data and entry_tf in all_data[sym]:
                        df = all_data[sym][entry_tf]
                        if not df.empty:
                            current_prices[sym] = float(df['close'].iloc[-1])

                # Trailing stop
                for sym in list(self.portfolio.positions.keys()):
                    if sym in current_prices and sym in all_data:
                        pos = self.portfolio.positions[sym]
                        entry_data = all_data[sym].get(entry_tf, pd.DataFrame())
                        new_sl = self.trailing.update(pos, current_prices[sym], df=entry_data)
                        pos['stop_loss'] = new_sl

                # Update positions
                closed = self.portfolio.update_positions(current_prices, datetime.now())
                for trade in closed:
                    self.closed_trades.append(trade)
                    self.perf_tracker.add_trade(trade)
                    self.notifier.send_trade_closed(trade)
                    if trade['symbol'] in self.tp_levels:
                        del self.tp_levels[trade['symbol']]

                # Signals
                result = self.brain.process_all_symbols(
                    all_data, self.portfolio.balance,
                    len(self.portfolio.positions), self.initial_balance
                )

                signals = self.corr_filter.filter_signals(result['signals'], self.portfolio.positions)

                for signal in signals:
                    self.execute_trade(signal, datetime.now())
                    self.notifier.send_signal(signal)

                equity = self.portfolio.get_equity()
                self.equity_history.append({
                    'timestamp': datetime.now(),
                    'equity': equity,
                    'balance': self.portfolio.balance,
                    'open_trades': len(self.portfolio.positions)
                })
                self.perf_tracker.add_equity_point(datetime.now(), equity)

                # Dashboard
                stats = self.perf_tracker.get_advanced_stats(self.initial_balance)
                self.dashboard.display(
                    self.portfolio.get_portfolio_summary(),
                    self.closed_trades,
                    self.equity_history,
                    signals,
                    stats,
                    mode="PAPER"
                )

                if cycle % 10 == 0:
                    self._save_state()

                if cycle % 60 == 0:
                    self.corr_filter.calculate_correlations(all_data, mid_tf)

                time.sleep(self.update_interval)

            except KeyboardInterrupt:
                self.logger.info("\n⏹ Stopping paper trading...")
                self.is_running = False
                self._save_state()
                self._final_report()
                break
            except Exception as e:
                self.logger.error(f"Cycle {cycle} error: {e}")
                import traceback
                traceback.print_exc()
                time.sleep(10)

    def _run_saved(self):
        self.logger.info("Loading saved data...")
        all_data = self.data_manager.get_all_data(source="saved", limit=5000)

        entry_tf = self.config['timeframes']['entry']
        all_ts = set()
        for sym in self.config['symbols']:
            if sym in all_data and entry_tf in all_data[sym]:
                all_ts.update(all_data[sym][entry_tf].index.tolist())
        all_ts = sorted(all_ts)

        if not all_ts:
            self.logger.error("No saved data!")
            return

        mid_tf = self.config['timeframes']['mid']
        self.corr_filter.calculate_correlations(all_data, mid_tf)

        total = len(all_ts)
        self.logger.info(f"Simulating {total} candles...")

        for step, ts in enumerate(all_ts):
            if not self.is_running:
                break

            current_prices = {}
            for sym in self.config['symbols']:
                if sym in all_data and entry_tf in all_data[sym]:
                    df = all_data[sym][entry_tf]
                    if ts in df.index:
                        current_prices[sym] = float(df.loc[ts, 'close'])

            # Trailing
            for sym in list(self.portfolio.positions.keys()):
                if sym in current_prices and sym in all_data:
                    pos = self.portfolio.positions[sym]
                    entry_data = all_data[sym].get(entry_tf, pd.DataFrame())
                    if not entry_data.empty:
                        mask = entry_data.index <= ts
                        recent = entry_data[mask].tail(50)
                        new_sl = self.trailing.update(pos, current_prices[sym], df=recent)
                        pos['stop_loss'] = new_sl

            closed = self.portfolio.update_positions(current_prices, ts)
            for trade in closed:
                self.closed_trades.append(trade)
                self.perf_tracker.add_trade(trade)

            if step % 5 == 0:
                sliced = {}
                for sym in self.config['symbols']:
                    if sym not in all_data:
                        continue
                    sliced[sym] = {}
                    for tf, df in all_data[sym].items():
                        if not df.empty:
                            mask = df.index <= ts
                            sliced[sym][tf] = df[mask].tail(250)

                result = self.brain.process_all_symbols(
                    sliced, self.portfolio.balance,
                    len(self.portfolio.positions), self.initial_balance
                )

                signals = self.corr_filter.filter_signals(result['signals'], self.portfolio.positions)
                for signal in signals:
                    self.execute_trade(signal, ts)

            equity = self.portfolio.get_equity()
            self.equity_history.append({'timestamp': ts, 'equity': equity, 'balance': self.portfolio.balance})
            self.perf_tracker.add_equity_point(ts, equity)

            if step % max(total // 20, 1) == 0:
                pct = (step / total) * 100
                self.logger.info(f"[{pct:5.1f}%] Bal=${self.portfolio.balance:.2f} Trades={len(self.closed_trades)}")

        self.balance = self.portfolio.balance
        self._save_state()
        self._final_report()

    def execute_trade(self, signal, timestamp=None):
        position = self.portfolio.open_position(
            symbol=signal['symbol'], direction=signal['direction'],
            entry_price=signal['entry_price'], size=signal['position_size'],
            stop_loss=signal['stop_loss'], take_profit=signal['take_profit'],
            timestamp=timestamp
        )
        if position and self.partial_tp.enabled:
            self.tp_levels[signal['symbol']] = self.partial_tp.calculate_tp_levels(
                signal['entry_price'], signal['stop_loss'], signal['direction']
            )
        return position

    def close_trade(self, trade, price, reason="manual"):
        return self.portfolio.close_position(trade['symbol'], price, reason)

    def _save_state(self):
        self.storage.save_trades(self.closed_trades, "paper_trades.json")

    def _final_report(self):
        stats = self.perf_tracker.get_advanced_stats(self.initial_balance)
        self.perf_tracker.print_report(stats, self.initial_balance)
