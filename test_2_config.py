#!/usr/bin/env python3
"""تست 2: بارگذاری config و ترکیب با .env"""
from configs.config_loader import get_config

print("=" * 50)
print("🧪 تست 2: Config Loader")
print("=" * 50)

try:
    config = get_config()
    
    api_key = config.get('api', {}).get('key')
    secret = config.get('api', {}).get('secret')
    base_url = config.get('api', {}).get('base_url')
    
    print(f"API Key: {api_key[:15] if api_key else 'None'}...")
    print(f"Secret: {secret[:15] if secret else 'None'}...")
    print(f"Base URL: {base_url}")
    
    if api_key and secret:
        print("\n✅ مرحله 2 موفق: Config کلیدها رو از .env خوند")
    else:
        print("\n❌ مرحله 2 ناموفق: config_loader.py رو اصلاح کنید")
        
except Exception as e:
    print(f"\n❌ خطا: {e}")
