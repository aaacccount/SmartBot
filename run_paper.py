#!/usr/bin/env python3
from core.dotenv_loader import *
"""
Paper trading runner
Usage: python run_paper.py [online|saved]
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from configs.config_loader import get_config
from utils.logger import setup_logger
from engine.paper_engine import PaperEngine
from models.ml_model import MLModel


def run():
    config = get_config()
    logger = setup_logger("PaperTrading", config['logging']['level'], config['logging']['file'])

    source = sys.argv[1] if len(sys.argv) > 1 else "online"
    config['paper_trading']['data_source'] = source

    ml_model = None
    if config.get('ml', {}).get('enabled', False):
        ml_model = MLModel(config)
        if not ml_model.load():
            ml_model = None

    logger.info(f"📝 Starting paper trading (source: {source})")
    engine = PaperEngine(config, ml_model)
    engine.run()

    stats = engine.get_stats()
    print("\n" + "=" * 50)
    print("  PAPER TRADING RESULTS")
    print("=" * 50)
    for k, v in stats.items():
        print(f"  {k:30s}: {v}")


if __name__ == '__main__':
    run()
