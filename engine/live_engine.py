import time
import ccxt
from datetime import datetime
from engine.base_engine import BaseEngine
from engine.portfolio_manager import PortfolioManager
from core.brain import Brain
from data.data_manager import DataManager
from utils.logger import get_logger
from data.data_storage import DataStorage


class LiveEngine(BaseEngine):
    def __init__(self, config, ml_model=None):
        super().__init__(config)
        self.initial_balance = config['live_trading']['initial_balance']
        self.balance = self.initial_balance
        self.portfolio = PortfolioManager(config, self.initial_balance)
        self.brain = Brain(config, ml_model)
        self.data_manager = DataManager(config)
        self.storage = DataStorage()
        self.is_running = False
        self.dry_run = config['live_trading'].get('dry_run', True)
        self.logger = get_logger("LiveEngine")

        self._init_exchange()

    def _init_exchange(self):
        exchange_name = self.config['exchange']['name']
        exchange_class = getattr(ccxt, exchange_name)
        self.exchange = exchange_class({
            'apiKey': self.config['exchange']['api_key'],
            'secret': self.config['exchange']['api_secret'],
            'enableRateLimit': True,
            'options': {'defaultType': 'future'}
        })
        if self.config['exchange'].get('testnet', True):
            self.exchange.set_sandbox_mode(True)

    def run(self):
        self.logger.info("=" * 60)
        self.logger.info("  LIVE TRADING ENGINE STARTED")
        self.logger.info(f"  Dry run: {self.dry_run}")
        self.logger.info("=" * 60)

        if not self.dry_run:
            self.logger.warning("⚠️  LIVE TRADING WITH REAL MONEY! ⚠️")
            self.logger.warning("Press Ctrl+C within 10 seconds to cancel...")
            time.sleep(10)

        self.is_running = True
        cycle = 0

        while self.is_running:
            try:
                cycle += 1
                self.logger.info(f"\n--- Live Cycle {cycle} ---")

                all_data = self.data_manager.get_all_data(source="online", limit=200)

                current_prices = {}
                entry_tf = self.config['timeframes']['entry']
                for symbol in self.config['symbols']:
                    ticker = self.data_manager.fetcher.fetch_ticker(symbol)
                    if ticker:
                        current_prices[symbol] = ticker['last']

                closed = self.portfolio.update_positions(current_prices, datetime.now())
                self.closed_trades.extend(closed)
                for trade in closed:
                    if not self.dry_run:
                        self._execute_close_order(trade)

                result = self.brain.process_all_symbols(
                    all_data,
                    self.portfolio.balance,
                    len(self.portfolio.positions),
                    self.initial_balance
                )

                for signal in result['signals']:
                    trade = self.execute_trade(signal, datetime.now())
                    if trade and not self.dry_run:
                        self._execute_open_order(signal)

                self.equity_history.append({
                    'timestamp': datetime.now(),
                    'equity': self.portfolio.get_equity(),
                    'balance': self.portfolio.balance,
                    'open_trades': len(self.portfolio.positions)
                })

                self._print_status()

                if cycle % 5 == 0:
                    self.storage.save_trades(self.closed_trades, "live_trades.json")

                time.sleep(60)

            except KeyboardInterrupt:
                self.logger.info("\nStopping live trading...")
                self.is_running = False
                self.storage.save_trades(self.closed_trades, "live_trades.json")
                break
            except Exception as e:
                self.logger.error(f"Error in cycle {cycle}: {e}")
                time.sleep(30)

    def execute_trade(self, signal, timestamp=None):
        position = self.portfolio.open_position(
            symbol=signal['symbol'],
            direction=signal['direction'],
            entry_price=signal['entry_price'],
            size=signal['position_size'],
            stop_loss=signal['stop_loss'],
            take_profit=signal['take_profit'],
            timestamp=timestamp
        )
        return position

    def close_trade(self, trade, price, reason="manual"):
        return self.portfolio.close_position(trade['symbol'], price, reason)

    def _execute_open_order(self, signal):
        try:
            side = 'buy' if signal['direction'] == 'long' else 'sell'
            order = self.exchange.create_order(
                symbol=signal['symbol'],
                type='market',
                side=side,
                amount=signal['position_size']
            )
            self.logger.info(f"Order placed: {order['id']}")

            self.exchange.create_order(
                symbol=signal['symbol'],
                type='stop_loss',
                side='sell' if side == 'buy' else 'buy',
                amount=signal['position_size'],
                price=signal['stop_loss']
            )

            self.exchange.create_order(
                symbol=signal['symbol'],
                type='take_profit',
                side='sell' if side == 'buy' else 'buy',
                amount=signal['position_size'],
                price=signal['take_profit']
            )

        except Exception as e:
            self.logger.error(f"Order execution error: {e}")

    def _execute_close_order(self, trade):
        try:
            side = 'sell' if trade['direction'] == 'long' else 'buy'
            order = self.exchange.create_order(
                symbol=trade['symbol'],
                type='market',
                side=side,
                amount=trade['size']
            )
            self.logger.info(f"Close order placed: {order['id']}")
        except Exception as e:
            self.logger.error(f"Close order error: {e}")

    def _print_status(self):
        summary = self.portfolio.get_portfolio_summary()
        self.logger.info(
            f"Balance: ${summary['balance']:.2f} | "
            f"Equity: ${summary['equity']:.2f} | "
            f"Open: {summary['open_positions']} | "
            f"Closed: {len(self.closed_trades)}"
        )
