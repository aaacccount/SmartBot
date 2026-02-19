import pandas as pd
from datetime import datetime, timedelta
from data.data_fetcher import DataFetcher
from data.data_storage import DataStorage
from utils.logger import get_logger


class DataManager:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("DataManager")
        self.fetcher = DataFetcher(config)
        self.storage = DataStorage()
        self.cache = {}

    def get_data(self, symbol, timeframe, source="online", since=None, limit=1000):
        cache_key = f"{symbol}_{timeframe}"

        if source == "saved":
            df = self.storage.load(symbol, timeframe)
            if df.empty:
                self.logger.warning(f"No saved data, fetching online for {symbol} {timeframe}")
                df = self.fetcher.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
                if not df.empty:
                    self.storage.save(df, symbol, timeframe)
        else:
            df = self.fetcher.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
            if not df.empty:
                self.storage.update(df, symbol, timeframe)

        self.cache[cache_key] = df
        return df

    def get_multi_timeframe_data(self, symbol, source="online", since=None, limit=1000):
        timeframes = [
            self.config['timeframes']['higher'],
            self.config['timeframes']['mid'],
            self.config['timeframes']['lower'],
            self.config['timeframes']['entry']
        ]
        data = {}
        for tf in timeframes:
            data[tf] = self.get_data(symbol, tf, source, since, limit)
        return data

    def get_all_data(self, source="online", since=None, limit=1000):
        all_data = {}
        for symbol in self.config['symbols']:
            self.logger.info(f"Loading data for {symbol}...")
            all_data[symbol] = self.get_multi_timeframe_data(symbol, source, since, limit)
        return all_data

    def download_and_save(self, since=None, limit=5000):
        self.logger.info("Downloading and saving all data...")
        for symbol in self.config['symbols']:
            timeframes = [
                self.config['timeframes']['higher'],
                self.config['timeframes']['mid'],
                self.config['timeframes']['lower'],
                self.config['timeframes']['entry']
            ]
            for tf in timeframes:
                df = self.fetcher.fetch_ohlcv(symbol, tf, since=since, limit=limit)
                if not df.empty:
                    self.storage.save(df, symbol, tf)
        self.logger.info("All data downloaded and saved successfully.")

    def get_latest_candle(self, symbol, timeframe):
        df = self.fetcher.fetch_ohlcv(symbol, timeframe, limit=2)
        if not df.empty:
            return df.iloc[-1]
        return None
