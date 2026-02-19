from datetime import datetime, time
import pandas as pd
import numpy as np
from utils.logger import get_logger


class KillZones:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("KillZones")

        self.zones = {
            'asian_range': {
                'start': time(0, 0), 'end': time(8, 0),
                'weight': 0.3, 'description': 'Asian Range Building'
            },
            'london_open': {
                'start': time(7, 0), 'end': time(10, 0),
                'weight': 0.9, 'description': 'London Open Kill Zone'
            },
            'london_session': {
                'start': time(8, 0), 'end': time(16, 0),
                'weight': 0.7, 'description': 'London Session'
            },
            'ny_open': {
                'start': time(12, 0), 'end': time(15, 0),
                'weight': 1.0, 'description': 'NY Open Kill Zone'
            },
            'london_ny_overlap': {
                'start': time(12, 0), 'end': time(16, 0),
                'weight': 0.95, 'description': 'London/NY Overlap'
            },
            'ny_session': {
                'start': time(13, 0), 'end': time(21, 0),
                'weight': 0.7, 'description': 'NY Session'
            },
            'london_close': {
                'start': time(15, 0), 'end': time(17, 0),
                'weight': 0.6, 'description': 'London Close'
            },
            'ny_lunch': {
                'start': time(16, 0), 'end': time(18, 0),
                'weight': 0.2, 'description': 'NY Lunch (Avoid)'
            },
            'off_hours': {
                'start': time(21, 0), 'end': time(0, 0),
                'weight': 0.1, 'description': 'Off Hours'
            },
        }

    def _time_in_range(self, t, start, end):
        if start <= end:
            return start <= t <= end
        else:
            return t >= start or t <= end

    def get_active_zones(self, timestamp):
        if isinstance(timestamp, datetime):
            t = timestamp.time()
        elif isinstance(timestamp, pd.Timestamp):
            t = timestamp.time()
        else:
            t = timestamp

        active = []
        for name, zone in self.zones.items():
            if self._time_in_range(t, zone['start'], zone['end']):
                active.append({
                    'name': name,
                    'weight': zone['weight'],
                    'description': zone['description']
                })

        if not active:
            return [{'name': 'off_hours', 'weight': 0.1, 'description': 'Off Hours'}]

        active.sort(key=lambda x: x['weight'], reverse=True)
        return active

    def get_best_zone(self, timestamp):
        zones = self.get_active_zones(timestamp)
        return zones[0] if zones else {'name': 'off_hours', 'weight': 0.1}

    def should_trade(self, timestamp, min_weight=0.5):
        best = self.get_best_zone(timestamp)
        return best['weight'] >= min_weight, best

    def get_session_bias(self, timestamp, df=None):
        best = self.get_best_zone(timestamp)
        result = {
            'zone': best,
            'tradeable': best['weight'] >= 0.5,
            'weight': best['weight'],
            'asian_range': None
        }

        if df is not None and not df.empty and best['name'] in ('london_open', 'ny_open'):
            asian_range = self.get_asian_range(df, timestamp)
            result['asian_range'] = asian_range

        return result

    def get_asian_range(self, df, current_timestamp=None):
        try:
            if current_timestamp is not None:
                today = current_timestamp.date() if isinstance(current_timestamp, datetime) else current_timestamp
            else:
                today = df.index[-1].date()

            asian_mask = (
                (df.index.time >= time(0, 0)) &
                (df.index.time < time(8, 0))
            )

            if current_timestamp is not None:
                date_mask = df.index.date == today if hasattr(df.index, 'date') else pd.Series(True, index=df.index)
                asian_candles = df[asian_mask & date_mask] if hasattr(df.index, 'date') else df[asian_mask]
            else:
                asian_candles = df[asian_mask]

            if asian_candles.empty:
                asian_candles = df[asian_mask].tail(50)

            if asian_candles.empty:
                return None

            return {
                'high': float(asian_candles['high'].max()),
                'low': float(asian_candles['low'].min()),
                'range': float(asian_candles['high'].max() - asian_candles['low'].min()),
                'mid': float((asian_candles['high'].max() + asian_candles['low'].min()) / 2),
                'volume': float(asian_candles['volume'].sum()),
                'candle_count': len(asian_candles)
            }
        except Exception as e:
            self.logger.debug(f"Asian range error: {e}")
            return None

    def score_entry_timing(self, timestamp):
        best = self.get_best_zone(timestamp)
        weight = best['weight']

        if weight >= 0.9:
            grade = 'A+'
        elif weight >= 0.7:
            grade = 'A'
        elif weight >= 0.5:
            grade = 'B'
        elif weight >= 0.3:
            grade = 'C'
        else:
            grade = 'D'

        return {
            'grade': grade,
            'weight': weight,
            'zone_name': best['name'],
            'tradeable': weight >= 0.5
        }
