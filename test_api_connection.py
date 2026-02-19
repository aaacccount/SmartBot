# test_api_connection.py
from configs.config_loader import get_config
from data.data_manager import DataManager
from datetime import datetime

config = get_config()
print(f"🔑 API Key: {config['api']['key'][:10]}...")

dm = DataManager(config)
data = dm.get_all_data(source='online', limit=10)

if data:
    print("✅ API کار می‌کنه! داده دریافت شد.")
    print(f"📊 تعداد ردیف: {len(data)}")
else:
    print("❌ API کار نمی‌کنه!")
