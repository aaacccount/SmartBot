#!/usr/bin/env python3
"""تست Volume Profile"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from configs.config_loader import get_config
from utils.logger import setup_logger
from core.volume_profile import VolumeProfile
from colorama import Fore, Style, init
import pandas as pd

init(autoreset=True)

config = get_config()
logger = setup_logger("TestVP", "INFO")
vp = VolumeProfile(config)

print(f"\n{Fore.CYAN}{'═' * 60}")
print(f"  📊 Volume Profile Test")
print(f"{'═' * 60}{Style.RESET_ALL}\n")

# Get data
from data.data_fetcher import DataFetcher
fetcher = DataFetcher(config)

symbol = config['symbols'][0]
print(f"  Fetching {symbol} 1h data...")
df = fetcher.fetch_ohlcv(symbol, '1h', limit=200)

if df.empty:
    print(f"  {Fore.RED}❌ No data!{Style.RESET_ALL}")
    sys.exit(1)

print(f"  Got {len(df)} candles\n")

# Full analysis
result = vp.analyze(df)

if result is None:
    print(f"  {Fore.RED}❌ Analysis failed!{Style.RESET_ALL}")
    sys.exit(1)

profile = result['profile']
current = result['current_price']

# POC
poc = result['poc']
print(f"  {Fore.YELLOW}📍 POC (Point of Control):{Style.RESET_ALL}")
print(f"     Price: ${poc['price']:,.2f}")
print(f"     Volume: {poc['volume_pct']:.1f}% of total")

# Value Area
print(f"\n  {Fore.YELLOW}📐 Value Area ({vp.va_percentage}%):{Style.RESET_ALL}")
va = profile['value_area']
print(f"     VAH: ${va['high']:,.2f}")
print(f"     VAL: ${va['low']:,.2f}")
print(f"     Width: {va['width_pct']:.2f}%")

# Price Position
print(f"\n  {Fore.YELLOW}📊 Price Position:{Style.RESET_ALL}")
print(f"     Current: ${current:,.2f}")
print(f"     Position: {result['price_position']}")
print(f"     Bias: {result['bias']}")

# HVN
print(f"\n  {Fore.YELLOW}🏔️ High Volume Nodes ({len(profile['hvn'])}):{Style.RESET_ALL}")
for h in profile['hvn'][:5]:
    bar_len = int(h['strength'] * 15)
    print(f"     ${h['price']:>10,.2f} {'█' * bar_len} ({h['volume_pct']:.1f}%)")

# LVN
print(f"\n  {Fore.YELLOW}🏜️ Low Volume Nodes ({len(profile['lvn'])}):{Style.RESET_ALL}")
for l in profile['lvn'][:5]:
    bar_len = int(l['weakness'] * 5)
    print(f"     ${l['price']:>10,.2f} {'░' * bar_len} ({l['volume_pct']:.1f}%)")

# Delta
delta = result['delta']
if delta:
    print(f"\n  {Fore.YELLOW}📊 Volume Delta:{Style.RESET_ALL}")
    cum = delta['cumulative_delta']
    emoji = "🟢" if cum > 0 else "🔴"
    print(f"     Cumulative: {emoji} {cum:,.0f}")
    print(f"     Trend: {delta['delta_trend']}")
    if delta['divergence'] != 'none':
        print(f"     ⚠️ DIVERGENCE: {delta['divergence']}")

# Institutional
inst = result['institutional']
if inst:
    print(f"\n  {Fore.YELLOW}🏛️ Institutional Activity:{Style.RESET_ALL}")
    print(f"     Moves: {inst['institutional_count']}")
    print(f"     Absorptions: {inst['absorption_count']}")
    print(f"     Exhaustions: {inst['exhaustion_count']}")
    print(f"     Direction: {inst['dominant_direction']}")

# S/R
sr = result['support_resistance']
print(f"\n  {Fore.YELLOW}📏 VP Support/Resistance:{Style.RESET_ALL}")
print(f"     {Fore.GREEN}Supports:{Style.RESET_ALL}")
for s in sr['supports'][:3]:
    print(f"       ${s['price']:>10,.2f} [{s['type']:4s}] {s['description']}")
print(f"     {Fore.RED}Resistances:{Style.RESET_ALL}")
for r in sr['resistances'][:3]:
    print(f"       ${r['price']:>10,.2f} [{r['type']:4s}] {r['description']}")

# POC Migration
print(f"\n  {Fore.YELLOW}🔄 POC Migration: {result['poc_migration']}{Style.RESET_ALL}")
print(f"  {Fore.YELLOW}📊 Distribution: {result['distribution']}{Style.RESET_ALL}")
print(f"  {Fore.YELLOW}🎯 Score Modifier: {result['score_modifier']:+.1f}{Style.RESET_ALL}")

# Visual Profile
print(f"\n  {Fore.YELLOW}📊 Volume Profile (visual):{Style.RESET_ALL}")
normalized = profile['normalized']
level_mids = profile['level_mids']
max_display = 30

for i in range(len(normalized) - 1, -1, -1):
    bar_len = int(normalized[i] * max_display)
    price = level_mids[i]

    if abs(price - poc['price']) < profile['bin_size']:
        color = Fore.RED + Style.BRIGHT
        marker = " ← POC"
    elif va['low'] <= price <= va['high']:
        color = Fore.BLUE
        marker = ""
    else:
        color = Fore.WHITE + Style.DIM
        marker = ""

    if abs(price - current) < profile['bin_size']:
        marker += " ◄ PRICE"

    print(f"  ${price:>10,.2f} {color}{'█' * bar_len}{Style.RESET_ALL}{marker}")

print(f"\n{Fore.GREEN}  ✅ Volume Profile test complete!{Style.RESET_ALL}\n")
