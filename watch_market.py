#!/usr/bin/env python3
import time
import os
from configs.config_loader import get_config
from data.data_fetcher import DataFetcher
from core.market_monitor import MarketMonitor
from colorama import Fore, Style, init

init(autoreset=True)

def draw_dashboard(states):
    os.system('cls' if os.name == 'nt' else 'clear')
    
    print(f"\n{Fore.CYAN}{'═'*60}")
    print(f"  🛡️ MARKET REGIME MONITOR")
    print(f"{'═'*60}{Style.RESET_ALL}\n")
    
    print(f"  {'Symbol':<12} | {'State':<10} | {'Action'}")
    print(f"  {'-'*12}-+-{'-'*10}-+-{'-'*30}")
    
    for sym, data in states.items():
        state = data['state']
        
        if state == 'WARNING':
            color = Fore.YELLOW
            action = "⏳ Wait for Breakout (Setup Orders)"
        elif state == 'ACTIVE':
            color = Fore.GREEN
            action = "✅ Trade Now (Execute)"
        elif state == 'CHOPPY':
            color = Fore.RED
            action = "⛔ Dangerous (Stop Trading)"
        else: # CALM
            color = Fore.WHITE
            action = "😴 Sleep (Scalp Only)"
            
        print(f"  {sym:<12} | {color}{state:<10}{Style.RESET_ALL} | {action}")

    print(f"\n  {Style.DIM}Last Update: {time.strftime('%H:%M:%S')}{Style.RESET_ALL}")

def main():
    config = get_config()
    fetcher = DataFetcher(config)
    monitor = MarketMonitor(config)
    
    states = {sym: {'state': 'CALM'} for sym in config['symbols']}
    
    print("Starting Monitor...")
    
    while True:
        try:
            for symbol in config['symbols']:
                df = fetcher.fetch_ohlcv(symbol, '15m', limit=100)
                if not df.empty:
                    new_state = monitor.update(df, symbol)
                    states[symbol] = {'state': new_state}
            
            draw_dashboard(states)
            time.sleep(30) # هر ۳۰ ثانیه
            
        except KeyboardInterrupt:
            print("\nStopped.")
            break
        except Exception as e:
            print(f"Error: {e}")
            time.sleep(5)

if __name__ == '__main__':
    main()
