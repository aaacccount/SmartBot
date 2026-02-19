# config/api_config.py

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass
class ToobitConfig:
    """تنظیمات API تووبیت"""
    api_key: str = os.getenv("TOOBIT_API_KEY", "")
    api_secret: str = os.getenv("TOOBIT_API_SECRET", "")
    base_url: str = "https://api.toobit.com"
    ws_url: str = "wss://stream.toobit.com/ws"
    testnet: bool = True
    testnet_url: str = "https://testnet-api.toobit.com"
    
@dataclass 
class TelegramConfig:
    """تنظیمات تلگرام"""
    bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id: str = os.getenv("TELEGRAM_CHAT_ID", "")
    admin_ids: list = None
    
    def __post_init__(self):
        admin_str = os.getenv("TELEGRAM_ADMIN_IDS", "")
        self.admin_ids = [int(x) for x in admin_str.split(",") if x]

@dataclass
class APIConfig:
    """تنظیمات کلی API"""
    toobit: ToobitConfig = None
    telegram: TelegramConfig = None
    
    def __post_init__(self):
        self.toobit = ToobitConfig()
        self.telegram = TelegramConfig()

api_config = APIConfig()
