#!/usr/bin/env python3
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from colorama import Fore, Style, init
init(autoreset=True)

def get_user_inputs():
    print(f"\n{Fore.CYAN}═══════════════════════════════════════")
    print(f"  📊 BACKTEST CONFIGURATION")
    print(f"═══════════════════════════════════════{Style.RESET_ALL}")
    
    # 1. Duration
    print(f"\n{Fore.YELLOW}Select Duration:{Style.RESET_ALL}")
    print(f"  1) 1 Day (Quick Test)")
    print(f"  2) 7 Days (1 Week)")
    print(f"  3) 14 Days (2 Weeks)")
    print(f"  4) 30 Days (1 Month)")
    print(f"  5) Custom Days")
    
    choice = input(f"  > Choice (1-5): ").strip()
    
    days = 30
    if choice == '1': days = 1
    elif choice == '2': days = 7
    elif choice == '3': days = 14
    elif choice == '4': days = 30
    elif choice == '5':
        try:
            days = int(input(f"  > Enter Days: "))
        except: days = 1
            
    print(f"\n{Fore.GREEN}Selected: {days} Days{Style.RESET_ALL}")
    return days

def run():
    days = get_user_inputs()
    
    # Load Modules
    from configs.config_loader import get_config
    from data.data_manager import DataManager
    from engine.backtest_engine import BacktestEngine
    from models.ml_model import MLModel
    from utils.logger import setup_logger
    
    config = get_config()
    logger = setup_logger("Backtest", "INFO")
    
    print(f"\n{Fore.CYAN}📥 Loading Data...{Style.RESET_ALL}")
    
    dm = DataManager(config)
    since = datetime.now() - timedelta(days=days)
    
    # Get Data
    all_data = dm.get_all_data(source="saved", since=since, limit=5000)
    
    # Filter to ensure data exists
    valid_data = {k: v for k, v in all_data.items() if v}
    if not valid_data:
        print(f"{Fore.RED}❌ No data found! Run download first.{Style.RESET_ALL}")
        return

    # Load ML
    ml_model = MLModel(config)
    ml_model.load()

    # Run Engine
    print(f"\n{Fore.GREEN}🚀 Starting Backtest Engine...{Style.RESET_ALL}")
    engine = BacktestEngine(config, valid_data, ml_model)
    
    # اینجا موتور شروع میکنه و داخلش پرینت میکنه
    stats = engine.run()
    
    print(f"\n{Fore.GREEN}✅ Finished!{Style.RESET_ALL}")

if __name__ == '__main__':
    try:
        run()
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}Stopped.{Style.RESET_ALL}")
