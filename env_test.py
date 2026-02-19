# test_env.py
from configs.env_loader import env_config

print("🧪 در حال تست .env...")
print("-" * 50)

try:
    env_config.validate()
    print(f"API Key: {env_config.api_key[:10] if env_config.api_key else 'None'}...")
    print(f"Secret Key: {env_config.secret_key[:10] if env_config.secret_key else 'None'}...")
    print(f"Base URL: {env_config.base_url}")
    print(f"Trading Mode: {env_config.trading_mode}")
    print(f"Initial Balance: ${env_config.initial_balance}")
    print("\n✅ همه چیز درست است!")
except Exception as e:
    print(f"\n❌ خطا: {e}")
