#!/usr/bin/env python3
import pandas as pd
import numpy as np
import os
from datetime import datetime, timedelta

def generate(symbol="BTC/USDT", days=30):
    print(f"🔨 Generating {days} days of fake data for {symbol}...")
    
    # Create folder
    base_dir = os.path.join(os.path.dirname(__file__), "data", "stored")
    os.makedirs(base_dir, exist_ok=True)
    
    # Generate timestamps
    end = datetime.now()
    start = end - timedelta(days=days)
    # 5m timeframe = 288 candles per day
    candles = days * 288
    dates = pd.date_range(start=start, periods=candles, freq='5min')
    
    # Generate Price Data (Random Walk)
    np.random.seed(42)
    returns = np.random.normal(0.0001, 0.02, candles)
    price = 65000 * np.cumprod(1 + returns)
    
    # Create DataFrame
    df = pd.DataFrame({
        'open': price * (1 + np.random.uniform(-0.001, 0.001, candles)),
        'high': price * (1 + np.random.uniform(0, 0.005, candles)),
        'low':  price * (1 - np.random.uniform(0, 0.005, candles)),
        'close': price,
        'volume': np.random.uniform(100, 1000, candles)
    }, index=dates)
    
    # Fix High/Low
    df['high'] = df[['open', 'close', 'high']].max(axis=1)
    df['low'] = df[['open', 'close', 'low']].min(axis=1)
    
    # Save for all timeframes
    symbol_clean = symbol.replace("/", "")
    
    # Save 5m
    path_5m = os.path.join(base_dir, f"{symbol_clean}_5m.csv")
    df.to_csv(path_5m)
    
    # Resample and save others
    df_1h = df.resample('1h').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 
        'close': 'last', 'volume': 'sum'
    }).dropna()
    path_1h = os.path.join(base_dir, f"{symbol_clean}_1h.csv")
    df_1h.to_csv(path_1h)
    
    df_4h = df.resample('4h').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 
        'close': 'last', 'volume': 'sum'
    }).dropna()
    path_4h = os.path.join(base_dir, f"{symbol_clean}_4h.csv")
    df_4h.to_csv(path_4h)
    
    df_15m = df.resample('15min').agg({
        'open': 'first', 'high': 'max', 'low': 'min', 
        'close': 'last', 'volume': 'sum'
    }).dropna()
    path_15m = os.path.join(base_dir, f"{symbol_clean}_15m.csv")
    df_15m.to_csv(path_15m)

    print(f"✅ Created files in: {base_dir}")
    print(f"   - {os.path.basename(path_5m)} ({len(df)} rows)")
    print(f"   - {os.path.basename(path_1h)} ({len(df_1h)} rows)")
    return path_5m

if __name__ == '__main__':
    generate("BTC/USDT", days=30) # Generate 30 days by default
