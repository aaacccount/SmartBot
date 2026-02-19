#!/usr/bin/env python3
from core.dotenv_loader import *
"""
🤖 Smart Money Concept Trading Bot
Main Entry Point - Professional Menu
"""
import sys
import os
import time
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from colorama import Fore, Back, Style, init
init(autoreset=True)


def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')


def print_banner():
    clear_screen()
    print(f"""
{Fore.CYAN}{Style.BRIGHT}
    ╔══════════════════════════════════════════════════════════╗
    ║                                                          ║
    ║   ███████╗███╗   ███╗ ██████╗    ██████╗  ██████╗ ████████╗║
    ║   ██╔════╝████╗ ████║██╔════╝    ██╔══██╗██╔═══██╗╚══██╔══╝║
    ║   ███████╗██╔████╔██║██║         ██████╔╝██║   ██║   ██║   ║
    ║   ╚════██║██║╚██╔╝██║██║         ██╔══██╗██║   ██║   ██║   ║
    ║   ███████║██║ ╚═╝ ██║╚██████╗    ██████╔╝╚██████╔╝   ██║   ║
    ║   ╚══════╝╚═╝     ╚═╝ ╚═════╝    ╚═════╝  ╚═════╝    ╚═╝   ║
    ║                                                          ║
    ║        Smart Money Concept Trading Bot v2.0              ║
    ║                                                          ║
    ╚══════════════════════════════════════════════════════════╝
{Style.RESET_ALL}""")


def print_menu():
    print(f"""
{Fore.WHITE}    ┌──────────────────────────────────────────────────────┐
    │                                                      │
    │  {Fore.YELLOW}📥 DATA{Fore.WHITE}                                              │
    │    {Fore.GREEN}1{Fore.WHITE}) Download Market Data                            │
    │    {Fore.GREEN}2{Fore.WHITE}) View Saved Data Info                            │
    │                                                      │
    │  {Fore.YELLOW}🧠 ML MODEL{Fore.WHITE}                                          │
    │    {Fore.GREEN}3{Fore.WHITE}) Train ML Model                                  │
    │    {Fore.GREEN}4{Fore.WHITE}) Evaluate Model & System Level                   │
    │                                                      │
    │  {Fore.YELLOW}📊 BACKTEST{Fore.WHITE}                                          │
    │    {Fore.GREEN}5{Fore.WHITE}) Run Backtest (Saved Data)                       │
    │    {Fore.GREEN}6{Fore.WHITE}) Run Backtest (Online Data)                      │
    │                                                      │
    │  {Fore.YELLOW}📝 PAPER TRADING{Fore.WHITE}                                     │
    │    {Fore.GREEN}7{Fore.WHITE}) Paper Trading - Online (Live Data)              │
    │    {Fore.GREEN}8{Fore.WHITE}) Paper Trading - Saved Data (Simulation)         │
    │                                                      │
    │  {Fore.YELLOW}⚡ LIVE TRADING{Fore.WHITE}                                      │
    │    {Fore.GREEN}9{Fore.WHITE}) Live Trading (Dry Run)                          │
    │   {Fore.RED}10{Fore.WHITE}) Live Trading (Real Money) ⚠️                    │
    │                                                      │
    │  {Fore.YELLOW}🔧 TOOLS{Fore.WHITE}                                             │
    │   {Fore.GREEN}11{Fore.WHITE}) Test Exchange Connection                        │
    │   {Fore.GREEN}12{Fore.WHITE}) View Config Settings                            │
    │   {Fore.GREEN}13{Fore.WHITE}) Edit Config                                     │
    │   {Fore.GREEN}14{Fore.WHITE}) View Logs                                       │
    │   {Fore.GREEN}15{Fore.WHITE}) Clean Logs & Results                            │
    │                                                      │
    │  {Fore.YELLOW}🚀 QUICK START{Fore.WHITE}                                       │
    │   {Fore.GREEN}16{Fore.WHITE}) Full Pipeline (Download→Train→Backtest)         │
    │   {Fore.GREEN}17{Fore.WHITE}) Quick Backtest (1 Month)                        │
    │                                                      │
    │   {Fore.RED} 0{Fore.WHITE}) Exit                                             │
    │                                                      │
    └──────────────────────────────────────────────────────┘
{Style.RESET_ALL}""")


def load_config():
    from configs.config_loader import get_config
    return get_config()


def setup_logging(config):
    from utils.logger import setup_logger
    return setup_logger("SmartMoneyBot", config['logging']['level'], config['logging']['file'])


def load_ml_model(config):
    if not config.get('ml', {}).get('enabled', False):
        return None
    try:
        from models.ensemble_model import EnsembleModel
        model = EnsembleModel(config)
        if model.load():
            return model
    except:
        pass
    try:
        from models.ml_model import MLModel
        model = MLModel(config)
        if model.load():
            return model
    except:
        pass
    return None


def action_download(config, logger):
    print(f"\n{Fore.CYAN}  📥 Downloading market data...{Style.RESET_ALL}")
    print(f"  Symbols: {', '.join(config['symbols'])}")
    print(f"  This may take 5-15 minutes\n")

    from data.data_manager import DataManager
    from datetime import datetime
    dm = DataManager(config)
    since = datetime.strptime(config['backtest']['start_date'], '%Y-%m-%d')
    dm.download_and_save(since=since)
    print(f"\n{Fore.GREEN}  ✅ Download complete!{Style.RESET_ALL}")


def action_data_info(config):
    data_dir = os.path.join(os.path.dirname(__file__), "data", "stored")
    if not os.path.exists(data_dir):
        print(f"\n{Fore.RED}  ❌ No data directory found!{Style.RESET_ALL}")
        return

    files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
    if not files:
        print(f"\n{Fore.YELLOW}  ⚠️ No data files found. Download data first.{Style.RESET_ALL}")
        return

    print(f"\n{Fore.CYAN}  📊 Saved Data Info:{Style.RESET_ALL}")
    print(f"  {'─' * 55}")

    total_size = 0
    for f in sorted(files):
        path = os.path.join(data_dir, f)
        size = os.path.getsize(path)
        total_size += size
        import pandas as pd
        try:
            df = pd.read_csv(path, index_col=0, nrows=1)
            df_full = pd.read_csv(path, index_col=0)
            rows = len(df_full)
            first = df_full.index[0]
            last = df_full.index[-1]
            print(f"  {f:35s} {rows:>6} rows  {size / 1024:>7.1f} KB  {first[:10]}→{last[:10]}")
        except:
            print(f"  {f:35s} {size / 1024:>7.1f} KB")

    print(f"  {'─' * 55}")
    print(f"  Total: {len(files)} files, {total_size / (1024 * 1024):.1f} MB")


def action_train(config, logger):
    print(f"\n{Fore.CYAN}  🧠 Training ML Model...{Style.RESET_ALL}")
    print(f"  This may take 2-10 minutes\n")

    from data.data_manager import DataManager
    from models.model_trainer import ModelTrainer
    from datetime import datetime

    dm = DataManager(config)
    since = datetime.strptime(config['backtest']['start_date'], '%Y-%m-%d')
    all_data = dm.get_all_data(source="saved", since=since, limit=5000)

    trainer = ModelTrainer(config)
    success = trainer.train(all_data)

    if success:
        print(f"\n{Fore.GREEN}  ✅ Model trained and saved!{Style.RESET_ALL}")
    else:
        print(f"\n{Fore.RED}  ❌ Training failed. Need more data?{Style.RESET_ALL}")


def action_evaluate():
    from model_evaluator import ModelEvaluator
    evaluator = ModelEvaluator()
    evaluator.run_full_evaluation()


def action_backtest(config, logger, source="saved"):
    print(f"\n{Fore.CYAN}  📊 Running Backtest ({source} data)...{Style.RESET_ALL}")

    from data.data_manager import DataManager
    from engine.backtest_engine import BacktestEngine
    from datetime import datetime

    dm = DataManager(config)
    since = datetime.strptime(config['backtest']['start_date'], '%Y-%m-%d')
    all_data = dm.get_all_data(source=source, since=since, limit=5000)

    ml_model = load_ml_model(config)
    engine = BacktestEngine(config, all_data, ml_model)
    stats = engine.run()


def action_paper(config, logger, source="online"):
    print(f"\n{Fore.CYAN}  📝 Starting Paper Trading ({source})...{Style.RESET_ALL}")
    print(f"  Press Ctrl+C to stop\n")

    from engine.paper_engine import PaperEngine
    config['paper_trading']['data_source'] = source
    ml_model = load_ml_model(config)
    engine = PaperEngine(config, ml_model)
    engine.run()


def action_live(config, logger, dry_run=True):
    config['live_trading']['dry_run'] = dry_run

    if not dry_run:
        print(f"\n{Fore.RED}{Style.BRIGHT}")
        print(f"  ⚠️  WARNING: REAL MONEY TRADING!")
        print(f"  ⚠️  This will use REAL funds!")
        print(f"  ⚠️  Make sure you tested with paper trading first!")
        print(f"{Style.RESET_ALL}")
        confirm = input(f"  Type 'YES I UNDERSTAND' to continue: ")
        if confirm != 'YES I UNDERSTAND':
            print(f"  Cancelled.")
            return

    print(f"\n{Fore.CYAN}  ⚡ Starting Live Trading (dry_run={dry_run})...{Style.RESET_ALL}")

    from engine.live_engine import LiveEngine
    ml_model = load_ml_model(config)
    engine = LiveEngine(config, ml_model)
    engine.run()


def action_test_exchange(config):
    print(f"\n{Fore.CYAN}  🔌 Testing Exchange Connection...{Style.RESET_ALL}\n")

    exchange_name = config['exchange']['name'].lower()
    if exchange_name == 'toobit':
        os.system(f'{sys.executable} test_toobit.py')
    else:
        from data.data_fetcher import DataFetcher
        fetcher = DataFetcher(config)
        for symbol in config['symbols'][:3]:
            df = fetcher.fetch_ohlcv(symbol, "1h", limit=5)
            if not df.empty:
                print(f"  ✅ {symbol}: ${df['close'].iloc[-1]:,.2f}")
            else:
                print(f"  ❌ {symbol}: Failed")


def action_view_config(config):
    print(f"\n{Fore.CYAN}  ⚙️ Current Configuration:{Style.RESET_ALL}")
    print(f"  {'─' * 50}")

    sections = {
        'Exchange': {
            'Name': config['exchange']['name'],
            'Testnet': config['exchange'].get('testnet', True),
            'API Key': '***' + config['exchange'].get('api_key', '')[-4:] if len(config['exchange'].get('api_key', '')) > 4 else 'Not set',
        },
        'Symbols': {
            'Count': len(config['symbols']),
            'List': ', '.join(config['symbols']),
        },
        'Timeframes': config.get('timeframes', {}),
        'Risk': config.get('risk', {}),
        'Backtest': config.get('backtest', {}),
        'ML': {
            'Enabled': config.get('ml', {}).get('enabled'),
            'Model': config.get('ml', {}).get('model_type'),
            'Features': len(config.get('ml', {}).get('features', [])),
        }
    }

    for section, data in sections.items():
        print(f"\n  {Fore.YELLOW}{section}:{Style.RESET_ALL}")
        if isinstance(data, dict):
            for k, v in data.items():
                print(f"    {k:25s}: {v}")
        else:
            print(f"    {data}")


def action_edit_config():
    config_path = os.path.join(os.path.dirname(__file__), "configs", "config.yaml")
    editor = os.environ.get('EDITOR', 'nano')
    os.system(f'{editor} {config_path}')


def action_view_logs():
    log_dir = os.path.join(os.path.dirname(__file__), "logs")
    if not os.path.exists(log_dir):
        print(f"\n{Fore.YELLOW}  No logs found.{Style.RESET_ALL}")
        return

    logs = sorted([f for f in os.listdir(log_dir) if f.endswith('.log')])
    if not logs:
        print(f"\n{Fore.YELLOW}  No log files found.{Style.RESET_ALL}")
        return

    latest = os.path.join(log_dir, logs[-1])
    print(f"\n{Fore.CYAN}  📋 Latest log: {logs[-1]}{Style.RESET_ALL}")
    print(f"  {'─' * 50}")
    os.system(f'tail -50 {latest}')


def action_clean():
    confirm = input(f"\n  {Fore.YELLOW}Clean logs and old results? (y/n): {Style.RESET_ALL}")
    if confirm.lower() != 'y':
        return

    import shutil
    dirs = ['logs']
    for d in dirs:
        path = os.path.join(os.path.dirname(__file__), d)
        if os.path.exists(path):
            for f in os.listdir(path):
                fp = os.path.join(path, f)
                if os.path.isfile(fp):
                    os.remove(fp)

    print(f"  {Fore.GREEN}✅ Cleaned!{Style.RESET_ALL}")


def action_full_pipeline(config, logger):
    print(f"\n{Fore.CYAN}{Style.BRIGHT}  🚀 FULL PIPELINE{Style.RESET_ALL}")
    print(f"  Download → Train → Backtest")
    print(f"  Estimated time: 15-60 minutes\n")

    start = time.time()

    print(f"\n{'━' * 50}")
    print(f"  Step 1/3: Downloading Data")
    print(f"{'━' * 50}")
    action_download(config, logger)

    print(f"\n{'━' * 50}")
    print(f"  Step 2/3: Training Model")
    print(f"{'━' * 50}")
    action_train(config, logger)

    print(f"\n{'━' * 50}")
    print(f"  Step 3/3: Running Backtest")
    print(f"{'━' * 50}")
    action_backtest(config, logger, "saved")

    elapsed = time.time() - start
    print(f"\n{Fore.GREEN}  🎉 Pipeline complete in {elapsed / 60:.1f} minutes!{Style.RESET_ALL}")


def action_quick_backtest(config, logger):
    print(f"\n{Fore.CYAN}  ⚡ Quick Backtest (Last 30 days)...{Style.RESET_ALL}")

    from datetime import datetime, timedelta
    config['backtest']['start_date'] = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
    config['backtest']['end_date'] = datetime.now().strftime('%Y-%m-%d')

    from data.data_manager import DataManager
    from engine.backtest_engine import BacktestEngine

    dm = DataManager(config)
    all_data = dm.get_all_data(source="online", limit=2000)
    ml_model = load_ml_model(config)
    engine = BacktestEngine(config, all_data, ml_model)
    engine.run()


def main():
    # CLI mode
    if len(sys.argv) > 1:
        parser = argparse.ArgumentParser(description='Smart Money Bot')
        parser.add_argument('--mode', choices=['backtest', 'paper', 'live', 'train', 'download', 'evaluate'])
        parser.add_argument('--source', choices=['online', 'saved'], default='online')
        args = parser.parse_args()

        config = load_config()
        logger = setup_logging(config)

        if args.mode == 'download':
            action_download(config, logger)
        elif args.mode == 'train':
            action_train(config, logger)
        elif args.mode == 'evaluate':
            action_evaluate()
        elif args.mode == 'backtest':
            action_backtest(config, logger, args.source)
        elif args.mode == 'paper':
            action_paper(config, logger, args.source)
        elif args.mode == 'live':
            action_live(config, logger)
        return

    # Interactive menu mode
    config = load_config()
    logger = setup_logging(config)

    while True:
        print_banner()
        print_menu()

        try:
            choice = input(f"  {Fore.GREEN}Enter choice [0-17]: {Style.RESET_ALL}").strip()
        except (KeyboardInterrupt, EOFError):
            print(f"\n\n  {Fore.CYAN}Goodbye! 👋{Style.RESET_ALL}\n")
            break

        try:
            if choice == '0':
                print(f"\n  {Fore.CYAN}Goodbye! 👋{Style.RESET_ALL}\n")
                break
            elif choice == '1':
                action_download(config, logger)
            elif choice == '2':
                action_data_info(config)
            elif choice == '3':
                action_train(config, logger)
            elif choice == '4':
                action_evaluate()
            elif choice == '5':
                action_backtest(config, logger, "saved")
            elif choice == '6':
                action_backtest(config, logger, "online")
            elif choice == '7':
                action_paper(config, logger, "online")
            elif choice == '8':
                action_paper(config, logger, "saved")
            elif choice == '9':
                action_live(config, logger, dry_run=True)
            elif choice == '10':
                action_live(config, logger, dry_run=False)
            elif choice == '11':
                action_test_exchange(config)
            elif choice == '12':
                action_view_config(config)
            elif choice == '13':
                action_edit_config()
                config = load_config()
            elif choice == '14':
                action_view_logs()
            elif choice == '15':
                action_clean()
            elif choice == '16':
                action_full_pipeline(config, logger)
            elif choice == '17':
                action_quick_backtest(config, logger)
            else:
                print(f"\n  {Fore.RED}Invalid choice!{Style.RESET_ALL}")

        except KeyboardInterrupt:
            print(f"\n\n  {Fore.YELLOW}⏹ Operation cancelled{Style.RESET_ALL}")
        except Exception as e:
            print(f"\n  {Fore.RED}Error: {e}{Style.RESET_ALL}")
            import traceback
            traceback.print_exc()

        if choice != '0':
            input(f"\n  {Fore.CYAN}Press Enter to continue...{Style.RESET_ALL}")


if __name__ == '__main__':
    main()
