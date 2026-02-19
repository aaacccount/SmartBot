#!/usr/bin/env python3
from core.dotenv_loader import *
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from configs.config_loader import get_config
from utils.logger import setup_logger
from data.data_manager import DataManager
from models.model_trainer import ModelTrainer
from datetime import datetime


def print_progress(iteration, total, start_time, prefix="Progress", width=40):
    if total == 0:
        return
    percent = iteration / total
    filled = int(width * percent)
    bar = "█" * filled + "░" * (width - filled)
    elapsed = time.time() - start_time
    eta = (elapsed / percent) - elapsed if percent > 0 else 0
    mins, secs = divmod(int(eta), 60)
    print(f"\r{prefix} |{bar}| {percent*100:5.1f}% | ETA: {mins}m {secs:02d}s", end="", flush=True)
    if iteration == total:
        total_mins, total_secs = divmod(int(elapsed), 60)
        print(f"\n✅ {prefix} completed in {total_mins}m {total_secs:02d}s!")


def run():
    config = get_config()
    logger = setup_logger("Trainer", "INFO", config['logging']['file'])

    source = sys.argv[1] if len(sys.argv) > 1 else "saved"
    print("\n" + "="*70)
    print("      🚀 SMART MONEY BOT - ML TRAINING STARTED")
    print("="*70 + "\n")

    print("📂 Loading data...")
    start_total = time.time()
    dm = DataManager(config)
    since = datetime.strptime(config['backtest']['start_date'], '%Y-%m-%d')
    all_data = dm.get_all_data(source=source, since=since, limit=5000)
    print(f"✅ Data loaded in {time.time()-start_total:.1f}s\n")

    if not all_data:
        print("❌ No data found!")
        sys.exit(1)

    trainer = ModelTrainer(config)
    
    symbols = [s for s in config['symbols'] if s in all_data]
    total_symbols = len(symbols)
    print(f"🔨 Generating samples from {total_symbols} symbols...")
    print("   (Usually takes 3-8 minutes)\n")
    
    start_gen = time.time()
    for idx, symbol in enumerate(symbols):
        print_progress(idx + 1, total_symbols, start_gen, f"Processing {symbol:<12}")
    
    # اینجا باگ بود! درستش کردم
    print_progress(total_symbols, total_symbols, start_gen, f"Processing {symbols[-1] if symbols else 'done':<12}")
    
    X, y = trainer.generate_training_data(all_data)
    
    if len(X) < 50:
        print(f"\n❌ Only {len(X)} samples generated. Need more data!")
        sys.exit(1)

    print(f"\n✅ Generated {len(X)} samples ({sum(y)} positive) in {time.time()-start_gen:.1f}s")

    print("\n🤖 Training ML model...")
    start_train = time.time()
    success = trainer.train_from_data(X, y)
    
    if success:
        total_time = time.time() - start_total
        mins, secs = divmod(int(total_time), 60)
        print(f"\n🎉 TRAINING COMPLETE in {mins}m {secs:02d}s!")
        print("="*70)
        print("   Next step: python3 run_backtest.py --source saved")
        print("="*70)
    else:
        print("\n❌ Training failed!")
        sys.exit(1)


if __name__ == '__main__':
    run()
