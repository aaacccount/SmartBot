#!/usr/bin/env python3
"""
📊 Volume Profile Scenario Predictor
پیش‌بینی دو سناریو بر اساس ساختار حجم
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from configs.config_loader import get_config
from data.data_fetcher import DataFetcher
from core.volume_profile import VolumeProfile
from colorama import Fore, Style, init

init(autoreset=True)

def predict_scenarios(symbol):
    config = get_config()
    fetcher = DataFetcher(config)
    vp = VolumeProfile(config)
    
    print(f"\n{Fore.CYAN}{'═' * 60}")
    print(f"  📊 Volume Profile Scenario Analysis: {symbol}")
    print(f"{'═' * 60}{Style.RESET_ALL}\n")

    # 1. Get Daily Data
    print(f"  📥 Fetching Daily Data...")
    df = fetcher.fetch_ohlcv(symbol, '1d', limit=100)
    
    if df.empty:
        print(f"  {Fore.RED}❌ Error fetching data{Style.RESET_ALL}")
        return

    current_price = df['close'].iloc[-1]
    
    # 2. Analyze Volume Profile
    print(f"  🧠 Analyzing Volume Structure...")
    analysis = vp.analyze(df)
    
    if not analysis:
        print(f"  {Fore.RED}❌ Analysis failed{Style.RESET_ALL}")
        return

    poc = analysis['poc']['price']
    vah = analysis['vah']
    val = analysis['val']
    hvn = analysis['hvn']
    
    # 3. Determine Position
    price_position = analysis['price_position']
    
    print(f"\n  {Fore.YELLOW}Current Market State:{Style.RESET_ALL}")
    print(f"  Price: ${current_price:,.2f}")
    print(f"  POC:   ${poc:,.2f} (Strongest Level)")
    print(f"  VAH:   ${vah:,.2f} (Upper Value)")
    print(f"  VAL:   ${val:,.2f} (Lower Value)")
    print(f"  Position: {Fore.CYAN}{price_position}{Style.RESET_ALL}")

    # 4. Generate Scenarios
    print(f"\n  {Fore.YELLOW}🔮 Predicted Scenarios:{Style.RESET_ALL}")
    
    # Find nearest levels
    nearest_support = val
    nearest_resistance = vah
    
    # Check if near HVN
    for h in hvn:
        if abs(h['price'] - current_price) / current_price < 0.01:
            print(f"  {Fore.GREEN}⚡ Price is VERY CLOSE to High Volume Node at ${h['price']:,.2f}{Style.RESET_ALL}")
    
    # Scenario A: Bullish (Reaction at Support)
    print(f"\n  {Fore.GREEN}🅰️ Scenario A (Bullish Reaction):{Style.RESET_ALL}")
    print(f"     IF price drops to ${val:,.2f} (VAL)")
    print(f"     AND shows rejection wick + volume spike")
    print(f"     THEN expect bounce to ${poc:,.2f} (POC)")
    print(f"     Action: LONG @ VAL, TP @ POC")

    # Scenario B: Bearish (Breakdown)
    print(f"\n  {Fore.RED}🅱️ Scenario B (Bearish Breakdown):{Style.RESET_ALL}")
    print(f"     IF price breaks below ${val:,.2f} (VAL)")
    print(f"     AND closes below with momentum")
    print(f"     THEN expect drop to next LVN (Gap)")
    print(f"     Action: SHORT @ Retest of VAL, TP @ Next Low")

    # Recommendation based on current price
    print(f"\n  {Fore.YELLOW}💡 Immediate Bias:{Style.RESET_ALL}")
    if current_price > poc:
        print(f"  {Fore.GREEN}Price > POC → Bulls in Control. Look for Longs at POC/VAL.{Style.RESET_ALL}")
    else:
        print(f"  {Fore.RED}Price < POC → Bears in Control. Look for Shorts at POC/VAH.{Style.RESET_ALL}")

if __name__ == '__main__':
    symbol = "BTC/USDT"
    if len(sys.argv) > 1:
        symbol = sys.argv[1]
    predict_scenarios(symbol)
