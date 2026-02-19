import ccxt
import pandas as pd
import numpy as np
import time
from datetime import datetime
from utils.logger import get_logger


class DataFetcher:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("DataFetcher")
        self.exchange = self._init_exchange()

    def _init_exchange(self):
        exchange_name = self.config['exchange']['name'].lower()

        # === Toobit (Custom) ===
        if exchange_name == 'toobit':
            from data.custom_exchange import ToobitAdapter
            self.logger.info("🔌 Using Toobit Custom Exchange")
            adapter = ToobitAdapter(self.config)
            return adapter

        # === ccxt Exchanges ===
        if exchange_name not in ccxt.exchanges:
            self.logger.error(f"Exchange '{exchange_name}' not found in ccxt!")
            self.logger.info(f"Available: {', '.join(ccxt.exchanges[:20])}...")
            raise ValueError(f"Unknown exchange: {exchange_name}")

        exchange_class = getattr(ccxt, exchange_name)
        exchange = exchange_class({
            'apiKey': self.config['exchange'].get('api_key', ''),
            'secret': self.config['exchange'].get('api_secret', ''),
            'enableRateLimit': True,
            'options': {'defaultType': 'future'}
        })

        if self.config['exchange'].get('testnet', True):
            try:
                exchange.set_sandbox_mode(True)
                self.logger.info(f"🔌 Using {exchange_name} TESTNET")
            except:
                self.logger.warning(f"{exchange_name} doesn't support sandbox mode")

        return exchange

    def fetch_ohlcv(self, symbol, timeframe, since=None, limit=1000):
        try:
            all_data = []

            if since is None:
                ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
                all_data = ohlcv
            else:
                since_ts = int(since.timestamp() * 1000) if isinstance(since, datetime) else since
                while True:
                    ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, since=since_ts, limit=limit)
                    if not ohlcv:
                        break
                    all_data.extend(ohlcv)
                    since_ts = ohlcv[-1][0] + 1
                    if len(ohlcv) < limit:
                        break

                    rate_limit = getattr(self.exchange, 'rateLimit', 200)
                    time.sleep(rate_limit / 1000)

            if not all_data:
                return pd.DataFrame()

            df = pd.DataFrame(all_data, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
            df = df[~df.index.duplicated(keep='last')]
            df.sort_index(inplace=True)

            for col in ['open', 'high', 'low', 'close', 'volume']:
                df[col] = df[col].astype(float)

            self.logger.info(f"Fetched {len(df)} candles: {symbol} {timeframe}")
            return df

        except Exception as e:
            self.logger.error(f"Fetch error {symbol} {timeframe}: {e}")
            return pd.DataFrame()

    def fetch_multi_timeframe(self, symbol, timeframes, since=None, limit=1000):
        data = {}
        for tf in timeframes:
            data[tf] = self.fetch_ohlcv(symbol, tf, since=since, limit=limit)
            time.sleep(0.5)
        return data

    def fetch_all_symbols(self, symbols, timeframes, since=None, limit=1000):
        all_data = {}
        for symbol in symbols:
            self.logger.info(f"Fetching {symbol}...")
            all_data[symbol] = self.fetch_multi_timeframe(symbol, timeframes, since, limit)
        return all_data

    def fetch_ticker(self, symbol):
        try:
            return self.exchange.fetch_ticker(symbol)
        except Exception as e:
            self.logger.error(f"Ticker error {symbol}: {e}")
            return None

    def fetch_order_book(self, symbol, limit=20):
        try:
            return self.exchange.fetch_order_book(symbol, limit=limit)
        except Exception as e:
            self.logger.error(f"OrderBook error {symbol}: {e}")
            return None
