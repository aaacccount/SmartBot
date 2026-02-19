#!/usr/bin/env python3
"""تست 4: DataManager می‌تواند داده بگیرد"""
from configs.config_loader import get_config
from data.data_manager import DataManager
from datetime import datetime, timedelta

print("=" * 50)
print("🧪 تست 4: DataManager")
print("=" * 50)

try:
    config = get_config()
    dm = DataManager(config)
    
    # دریافت 10 کندل آخر
    since = datetime.now() - timedelta(days=7)
    
    print("📡 در حال دریافت داده از API...")
    data = dm.get_all_data(source='online', since=since, limit=10)
    
    if data and len(data) > 0:
        print(f"✅ تعداد داده دریافتی: {len(data)}")
        print(f"📊 نمونه داده:")
        print(data.head() if hasattr(data, 'head') else data[:2])
        print("\n✅ مرحله 4 موفق: DataManager داده از API گرفت")
    else:
        print("❌ هیچ داده‌ای دریافت نشد")
        print("\n❌ مرحله 4 ناموفق")
        
except Exception as e:
    print(f"\n❌ خطا: {e}")
    import traceback
    traceback.print_exc()
