#!/usr/bin/env python3
import time
from configs.config_loader import get_config
from data.data_fetcher import DataFetcher
from core.reversal_detector import ReversalDetector
from colorama import Fore, Style

config = get_config()
fetcher = DataFetcher(config)
scanner = ReversalDetector(config)

print(f"\n{Fore.CYAN}🔍 Reversal Scanner Started...{Style.RESET_ALL}")
print(f"Watching: {config['symbols']}")

while True:
    try:
        for symbol in config['symbols']:
            # گرفتن دیتا (Online)
            df = fetcher.fetch_ohlcv(symbol, '15m', limit=100)
            df_4h = fetcher.fetch_ohlcv(symbol, '4h', limit=50)
            
            if not df.empty:
                alert = scanner.scan(df, df_4h, symbol)
                
                if alert:
                    print(f"\n{Fore.RED}{'═'*50}")
                    print(f"  {alert['signal_type']}")
                    print(f"  Symbol: {symbol}")
                    print(f"  Zone: {alert['zone']['type']} @ ${alert['price']:,.2f}")
                    print(f"  Session: {alert['session'].upper()}")
                    print(f"  Divergence: {alert['divergence']['type']}")
                    print(f"{'═'*50}{Style.RESET_ALL}\n")
        
        time.sleep(60) # هر ۱ دقیقه چک کن
        
    except Exception as e:
        print(f"Error: {e}")
        time.sleep(10)
