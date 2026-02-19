import pandas as pd
import numpy as np
from datetime import datetime, timedelta


def timeframe_to_minutes(tf):
    mapping = {
        '1m': 1, '3m': 3, '5m': 5, '15m': 15, '30m': 30,
        '1h': 60, '2h': 120, '4h': 240, '6h': 360,
        '8h': 480, '12h': 720, '1d': 1440, '1w': 10080
    }
    return mapping.get(tf, 60)


def timeframe_to_seconds(tf):
    return timeframe_to_minutes(tf) * 60


def calculate_atr(df, period=14):
    high = df['high']
    low = df['low']
    close = df['close']
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()
    return atr


def calculate_ema(series, period):
    return series.ewm(span=period, adjust=False).mean()


def calculate_rsi(series, period=14):
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / (avg_loss + 1e-10)
    rsi = 100 - (100 / (1 + rs))
    return rsi


def calculate_volume_profile(df, bins=20):
    price_range = np.linspace(df['low'].min(), df['high'].max(), bins + 1)
    volume_at_price = np.zeros(bins)
    for i in range(bins):
        mask = (df['close'] >= price_range[i]) & (df['close'] < price_range[i + 1])
        volume_at_price[i] = df.loc[mask, 'volume'].sum()
    poc_idx = np.argmax(volume_at_price)
    poc_price = (price_range[poc_idx] + price_range[poc_idx + 1]) / 2
    return {
        'volume_at_price': volume_at_price,
        'price_levels': price_range,
        'poc': poc_price,
        'poc_volume': volume_at_price[poc_idx]
    }


def get_session(timestamp):
    hour = timestamp.hour
    if 0 <= hour < 8:
        return "asian"
    elif 8 <= hour < 13:
        return "london"
    elif 13 <= hour < 21:
        return "newyork"
    else:
        return "off"


def format_number(num, decimals=2):
    if abs(num) >= 1e6:
        return f"{num / 1e6:.{decimals}f}M"
    elif abs(num) >= 1e3:
        return f"{num / 1e3:.{decimals}f}K"
    return f"{num:.{decimals}f}"


def pct_change(old, new):
    if old == 0:
        return 0
    return ((new - old) / abs(old)) * 100
