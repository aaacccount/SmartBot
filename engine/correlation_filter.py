import numpy as np
import pandas as pd
from utils.logger import get_logger


class CorrelationFilter:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("CorrFilter")
        self.threshold = config.get('risk', {}).get('max_correlation', 0.7)
        self.correlation_matrix = None
        self.last_update = None

    def calculate_correlations(self, all_data, timeframe='1h', lookback=100):
        returns = {}

        for symbol, data in all_data.items():
            if isinstance(data, dict) and timeframe in data:
                df = data[timeframe]
            elif isinstance(data, pd.DataFrame):
                df = data
            else:
                continue

            if not df.empty and len(df) > 10:
                ret = df['close'].pct_change().dropna().tail(lookback)
                if len(ret) > 10:
                    returns[symbol] = ret

        if len(returns) < 2:
            self.correlation_matrix = pd.DataFrame()
            return self.correlation_matrix

        min_len = min(len(v) for v in returns.values())
        aligned = {k: v.tail(min_len).values for k, v in returns.items()}

        returns_df = pd.DataFrame(aligned)
        self.correlation_matrix = returns_df.corr()

        self.logger.info(f"Correlation matrix updated ({len(returns)} symbols)")
        return self.correlation_matrix

    def filter_signals(self, signals, open_positions):
        if self.correlation_matrix is None or self.correlation_matrix.empty:
            return signals

        if not open_positions:
            return signals

        filtered = []
        for signal in signals:
            symbol = signal['symbol']
            is_blocked = False

            for open_sym, pos in open_positions.items():
                if symbol == open_sym:
                    is_blocked = True
                    break

                if (symbol in self.correlation_matrix.index and
                        open_sym in self.correlation_matrix.columns):
                    corr = self.correlation_matrix.loc[symbol, open_sym]
                    abs_corr = abs(corr)

                    if abs_corr > self.threshold:
                        open_dir = pos.get('direction', '')
                        same_direction = signal['direction'] == open_dir
                        high_positive_corr = corr > self.threshold and same_direction
                        high_negative_corr = corr < -self.threshold and not same_direction

                        if high_positive_corr or high_negative_corr:
                            self.logger.warning(
                                f"Filtered {symbol} ({signal['direction']}): "
                                f"corr={corr:.3f} with {open_sym} ({open_dir})"
                            )
                            is_blocked = True
                            break

            if not is_blocked:
                filtered.append(signal)

        return filtered

    def get_correlation_pairs(self, threshold=None):
        if threshold is None:
            threshold = self.threshold
        if self.correlation_matrix is None or self.correlation_matrix.empty:
            return []

        pairs = []
        symbols = self.correlation_matrix.columns.tolist()
        for i in range(len(symbols)):
            for j in range(i + 1, len(symbols)):
                corr = self.correlation_matrix.iloc[i, j]
                if abs(corr) > threshold:
                    pairs.append({
                        'symbol_1': symbols[i],
                        'symbol_2': symbols[j],
                        'correlation': corr
                    })

        pairs.sort(key=lambda x: abs(x['correlation']), reverse=True)
        return pairs
