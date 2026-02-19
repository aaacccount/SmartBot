#!/usr/bin/env python3
from core.dotenv_loader import *
"""
Live trading runner
Usage: python run_live.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from configs.config_loader import get_config
from utils.logger import setup_logger
from engine.live_engine import LiveEngine
from models.ml_model import MLModel


def run():
    config = get_config()
    logger = setup_logger("LiveTrading", config['logging']['level'], config['logging']['file'])

    ml_model = None
    if config.get('ml', {}).get('enabled', False):
        ml_model = MLModel(config)
        if not ml_model.load():
            ml_model = None

    logger.info("⚡ Starting live trading...")
    engine = LiveEngine(config, ml_model)
    engine.run()


if __name__ == '__main__':
    run()
