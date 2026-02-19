#!/usr/bin/env python3
"""ببینیم Toobit دقیقا چه دیتایی میده"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data.custom_exchange import ToobitExchange

toobit = ToobitExchange()

# Raw data بگیریم
import requests
params = {'symbol': 'BTCUSDT', 'interval': '1h', 'limit': 3}

# تست endpoint های مختلف
endpoints = [
    '/quote/v1/klines',
    '/api/v1/klines',
    '/v1/klines',
    '/openapi/quote/v1/klines',
]

for ep in endpoints:
    try:
        url = f"https://api.toobit.com{ep}"
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code == 200:
            data = resp.json()
            print(f"\n✅ Endpoint: {ep}")
            print(f"   Type: {type(data)}")
            
            if isinstance(data, list) and len(data) > 0:
                first = data[0]
                print(f"   Items in list: {len(data)}")
                print(f"   First item type: {type(first)}")
                
                if isinstance(first, list):
                    print(f"   Columns count: {len(first)}")
                    print(f"   First item: {first}")
                elif isinstance(first, dict):
                    print(f"   Keys: {list(first.keys())}")
                    print(f"   First item: {first}")
                    
            elif isinstance(data, dict):
                print(f"   Keys: {list(data.keys())}")
                if 'data' in data:
                    inner = data['data']
                    print(f"   data type: {type(inner)}")
                    if isinstance(inner, list) and len(inner) > 0:
                        print(f"   Items: {len(inner)}")
                        first = inner[0]
                        if isinstance(first, list):
                            print(f"   Columns: {len(first)}")
                        elif isinstance(first, dict):
                            print(f"   Keys: {list(first.keys())}")
                        print(f"   First: {first}")
                elif 'result' in data:
                    inner = data['result']
                    print(f"   result: {inner[:2] if isinstance(inner, list) else inner}")
                else:
                    for k, v in data.items():
                        print(f"   {k}: {type(v)} = {str(v)[:100]}")
            
            print(f"\n   Raw (first 500 chars):")
            print(f"   {resp.text[:500]}")
            break
        else:
            print(f"❌ {ep}: {resp.status_code}")
    except Exception as e:
        print(f"❌ {ep}: {e}")
