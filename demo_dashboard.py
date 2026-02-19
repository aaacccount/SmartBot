#!/usr/bin/env python3
"""
🚀 STANDALONE BACKTEST DEMO
نیاز به هیچ فایل دیگه‌ای نداره
"""
import time
import sys
import os
import random
from colorama import Fore, Style, init

init(autoreset=True)

# ============================================
# تنظیمات
# ============================================
DAYS_TO_TEST = 30       # چند روز تست کنیم؟
SPEED_MULTIPLIER = 50   # سرعت شبیه‌سازی (بالاتر=سریع‌تر)

# ============================================
# توابع گرافیکی
# ============================================
def get_terminal_width():
    try:
        return os.get_terminal_size().columns
    except:
        return 80

def draw_box(title, content_lines):
    width = min(get_terminal_width(), 70)
    print(f"{Fore.CYAN}╔{'═' * (width-2)}╗")
    
    # Title
    title_pad = (width - len(title) - 4) // 2
    print(f"{Fore.CYAN}║{' ' * title_pad}{Style.BRIGHT}{title}{Style.RESET_ALL}{Fore.CYAN}{' ' * (width - len(title) - title_pad - 4)}║")
    print(f"{Fore.CYAN}╠{'═' * (width-2)}╣")
    
    for line in content_lines:
        # Color codes mess up length, so we pad visually
        clean_len = len(line.replace(str(Fore.GREEN), '').replace(str(Fore.RED), '').replace(str(Style.RESET_ALL), ''))
        pad = width - clean_len - 3
        print(f"{Fore.CYAN}║ {line}{' ' * max(0, pad)}║")
        
    print(f"{Fore.CYAN}╚{'═' * (width-2)}╝{Style.RESET_ALL}")

def progress_bar(progress, width=30):
    filled = int(width * progress)
    return f"{Fore.GREEN}{'█' * filled}{Fore.WHITE}{'░' * (width - filled)}{Style.RESET_ALL}"

# ============================================
# شروع شبیه‌سازی
# ============================================
def run_demo():
    # پاک کردن صفحه
    os.system('cls' if os.name == 'nt' else 'clear')
    
    total_candles = DAYS_TO_TEST * 288  # 288 کندل 5 دقیقه‌ای در روز
    current = 0
    start_time = time.time()
    
    # آمار ترید
    trades = []
    
    print(f"{Fore.YELLOW}🔧 Initializing Demo...{Style.RESET_ALL}")
    time.sleep(1)
    
    try:
        while current < total_candles:
            # شبیه‌سازی زمان پردازش
            time.sleep(0.02) 
            
            current += SPEED_MULTIPLIER
            if current > total_candles: current = total_candles
            
            # محاسبات زمان
            progress = current / total_candles
            elapsed = time.time() - start_time
            eta = (elapsed / progress) - elapsed if progress > 0.01 else 0
            
            # شبیه‌سازی ترید رندوم
            if random.random() < 0.01: # احتمال 1% ترید در هر مرحله
                is_win = random.random() < 0.65 # 65% وین ریت
                tp_hit = random.choice(['TP1', 'TP2', 'SL']) if not is_win else random.choice(['TP1', 'TP2', 'TP3'])
                trades.append({'win': is_win, 'exit': tp_hit})
            
            # آمار زنده
            wins = len([t for t in trades if t['win']])
            losses = len(trades) - wins
            tp1 = len([t for t in trades if t['exit'] == 'TP1'])
            tp2 = len([t for t in trades if t['exit'] == 'TP2'])
            sl = len([t for t in trades if t['exit'] == 'SL'])
            
            # رسم داشبورد
            os.system('cls' if os.name == 'nt' else 'clear')
            
            bar = progress_bar(progress, 25)
            pct = f"{progress*100:.1f}%"
            
            mins, secs = divmod(int(elapsed), 60)
            hrs, mins = divmod(mins, 60)
            elapsed_str = f"{hrs:02d}:{mins:02d}:{secs:02d}"
            
            mins, secs = divmod(int(eta), 60)
            hrs, mins = divmod(mins, 60)
            eta_str = f"{hrs:02d}:{mins:02d}:{secs:02d}"
            
            content = [
                f"{Fore.WHITE}Symbol:   BTC/USDT (Demo Mode)",
                f"{Fore.WHITE}Period:   Last {DAYS_TO_TEST} Days",
                f"",
                f"{Fore.WHITE}Progress: [{bar}] {Fore.YELLOW}{pct}",
                f"{Fore.WHITE}Elapsed:  {elapsed_str}    ETA: {Fore.CYAN}{eta_str}",
                f"",
                f"{Fore.YELLOW}━━━━━━ Live Statistics ━━━━━━",
                f"{Fore.WHITE}Total Trades: {len(trades)}",
                f"{Fore.WHITE}✅ Wins: {Fore.GREEN}{wins}{Style.RESET_ALL}   ❌ Losses: {Fore.RED}{losses}",
                f"{Fore.WHITE}🎯 TP1: {tp1}   TP2: {tp2}   🛑 SL: {sl}",
            ]
            
            if len(trades) > 0:
                wr = (wins / len(trades)) * 100
                color = Fore.GREEN if wr > 50 else Fore.RED
                content.append(f"{Fore.WHITE}Win Rate:  {color}{wr:.1f}%")
            else:
                content.append(f"{Fore.WHITE}Win Rate:  --")
                
            draw_box("🚀 BACKTEST DASHBOARD", content)
            
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}⏹ Stopped by user.{Style.RESET_ALL}")

if __name__ == '__main__':
    run_demo()
