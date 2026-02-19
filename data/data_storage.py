import pandas as pd
import os
import json
from datetime import datetime
from utils.logger import get_logger


class DataStorage:
    def __init__(self, base_dir=None):
        self.logger = get_logger("DataStorage")
        if base_dir is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.data_dir = os.path.join(base_dir, "data", "stored")
        os.makedirs(self.data_dir, exist_ok=True)

    def _get_filepath(self, symbol, timeframe):
        safe_symbol = symbol.replace("/", "_")
        return os.path.join(self.data_dir, f"{safe_symbol}_{timeframe}.csv")

    def save(self, df, symbol, timeframe):
        filepath = self._get_filepath(symbol, timeframe)
        df.to_csv(filepath)
        self.logger.info(f"Saved {len(df)} candles to {filepath}")

    def load(self, symbol, timeframe):
        filepath = self._get_filepath(symbol, timeframe)
        if not os.path.exists(filepath):
            self.logger.warning(f"No saved data for {symbol} {timeframe}")
            return pd.DataFrame()
        df = pd.read_csv(filepath, index_col='timestamp', parse_dates=True)
        self.logger.info(f"Loaded {len(df)} candles from {filepath}")
        return df

    def exists(self, symbol, timeframe):
        return os.path.exists(self._get_filepath(symbol, timeframe))

    def update(self, df_new, symbol, timeframe):
        df_old = self.load(symbol, timeframe)
        if df_old.empty:
            self.save(df_new, symbol, timeframe)
            return df_new
        df = pd.concat([df_old, df_new])
        df = df[~df.index.duplicated(keep='last')]
        df.sort_index(inplace=True)
        self.save(df, symbol, timeframe)
        return df

    def save_trades(self, trades, filename="trades.json"):
        filepath = os.path.join(self.data_dir, filename)
        serializable = []
        for t in trades:
            st = {}
            for k, v in t.items():
                if isinstance(v, (datetime, pd.Timestamp)):
                    st[k] = v.isoformat()
                else:
                    st[k] = v
            serializable.append(st)
        with open(filepath, 'w') as f:
            json.dump(serializable, f, indent=2, default=str)
        self.logger.info(f"Saved {len(trades)} trades to {filepath}")

    def load_trades(self, filename="trades.json"):
        filepath = os.path.join(self.data_dir, filename)
        if not os.path.exists(filepath):
            return []
        with open(filepath, 'r') as f:
            return json.load(f)
