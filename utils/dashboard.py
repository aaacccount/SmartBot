import os
import sys
from datetime import datetime
from colorama import Fore, Back, Style, init

init(autoreset=True)


class Dashboard:
    def __init__(self):
        self.last_update = None

    def clear(self):
        os.system('cls' if os.name == 'nt' else 'clear')

    def _color_pnl(self, value):
        if value > 0:
            return f"{Fore.GREEN}+${value:.2f}{Style.RESET_ALL}"
        elif value < 0:
            return f"{Fore.RED}-${abs(value):.2f}{Style.RESET_ALL}"
        return f"${value:.2f}"

    def _color_pct(self, value):
        if value > 0:
            return f"{Fore.GREEN}+{value:.2f}%{Style.RESET_ALL}"
        elif value < 0:
            return f"{Fore.RED}{value:.2f}%{Style.RESET_ALL}"
        return f"{value:.2f}%"

    def _bar(self, value, max_val=100, width=20, color=Fore.GREEN):
        filled = int((value / max_val) * width) if max_val > 0 else 0
        filled = max(0, min(filled, width))
        return f"{color}{'█' * filled}{'░' * (width - filled)}{Style.RESET_ALL}"

    def display(self, portfolio_summary, closed_trades, equity_curve=None,
                active_signals=None, stats=None, mode="PAPER"):
        self.clear()
        self.last_update = datetime.now()

        balance = portfolio_summary.get('balance', 0)
        equity = portfolio_summary.get('equity', 0)
        positions = portfolio_summary.get('positions', {})

        print(f"{Fore.CYAN}╔{'═' * 68}╗")
        print(f"║  🤖 SMART MONEY BOT {'─' * 20} {mode:>10} MODE  ║")
        print(f"║  ⏰ {self.last_update.strftime('%Y-%m-%d %H:%M:%S')}{' ' * 37}║")
        print(f"╠{'═' * 68}╣{Style.RESET_ALL}")

        print(f"{Fore.CYAN}║{Style.RESET_ALL}  {'💰 Balance:':<20} {Fore.GREEN}${balance:>12,.2f}{Style.RESET_ALL}"
              f"{'│':>5}  {'📈 Equity:':<18} {Fore.GREEN}${equity:>12,.2f}{Style.RESET_ALL}")

        if stats:
            wr = stats.get('win_rate', 0)
            pf = stats.get('profit_factor', 0)
            if isinstance(wr, str):
                wr = float(wr.replace('%', ''))
            if isinstance(pf, str):
                pf = float(pf)
            total_pnl = stats.get('total_pnl', 0)
            if isinstance(total_pnl, str):
                total_pnl = float(total_pnl.replace('$', '').replace(',', ''))

            print(f"{Fore.CYAN}║{Style.RESET_ALL}  {'✅ Win Rate:':<20} "
                  f"{self._bar(wr, 100, 15)} {wr:.1f}%"
                  f"{'│':>3}  {'💵 Total PnL:':<18} {self._color_pnl(total_pnl)}")
            print(f"{Fore.CYAN}║{Style.RESET_ALL}  {'📊 Profit Factor:':<20} {pf:.2f}"
                  f"{'':>15}{'│':>3}  {'🔢 Trades:':<18} {len(closed_trades)}")

        print(f"{Fore.CYAN}╠{'═' * 68}╣{Style.RESET_ALL}")

        if positions:
            print(f"{Fore.CYAN}║{Style.RESET_ALL}  {Fore.YELLOW}📍 OPEN POSITIONS ({len(positions)}){Style.RESET_ALL}")
            print(f"{Fore.CYAN}║{Style.RESET_ALL}  {'Symbol':<12} {'Dir':<6} {'Entry':>10} {'SL':>10} {'TP':>10} {'uPnL':>10}")
            print(f"{Fore.CYAN}║{Style.RESET_ALL}  {'─' * 60}")

            for sym, pos in positions.items():
                dir_icon = "🟢" if pos['direction'] == 'long' else "🔴"
                upnl = pos.get('unrealized_pnl', 0)
                print(f"{Fore.CYAN}║{Style.RESET_ALL}  {dir_icon}{sym:<10} "
                      f"{pos['direction']:<6} "
                      f"${pos['entry_price']:>9.2f} "
                      f"${pos['stop_loss']:>9.2f} "
                      f"${pos['take_profit']:>9.2f} "
                      f"{self._color_pnl(upnl)}")
        else:
            print(f"{Fore.CYAN}║{Style.RESET_ALL}  {Fore.YELLOW}📍 NO OPEN POSITIONS{Style.RESET_ALL}")

        print(f"{Fore.CYAN}╠{'═' * 68}╣{Style.RESET_ALL}")

        if closed_trades:
            recent = closed_trades[-5:]
            print(f"{Fore.CYAN}║{Style.RESET_ALL}  {Fore.YELLOW}📝 RECENT TRADES (last {len(recent)}){Style.RESET_ALL}")
            for t in recent:
                pnl = t.get('pnl', 0)
                emoji = "✅" if pnl > 0 else "❌"
                reason = t.get('reason', '?')[:10]
                print(f"{Fore.CYAN}║{Style.RESET_ALL}  {emoji} {t.get('symbol', '?'):<10} "
                      f"{t.get('direction', '?'):<6} "
                      f"${t.get('entry_price', 0):>8.2f} → "
                      f"${t.get('exit_price', 0):>8.2f} "
                      f"{self._color_pnl(pnl):>15} "
                      f"[{reason}]")
        else:
            print(f"{Fore.CYAN}║{Style.RESET_ALL}  {Fore.YELLOW}📝 NO CLOSED TRADES YET{Style.RESET_ALL}")

        if active_signals:
            print(f"{Fore.CYAN}╠{'═' * 68}╣{Style.RESET_ALL}")
            print(f"{Fore.CYAN}║{Style.RESET_ALL}  {Fore.YELLOW}🔔 ACTIVE SIGNALS{Style.RESET_ALL}")
            for sig in active_signals[:3]:
                icon = "🟢" if sig['direction'] == 'long' else "🔴"
                print(f"{Fore.CYAN}║{Style.RESET_ALL}  {icon} {sig['symbol']:<10} "
                      f"{sig['direction']:<6} @ ${sig['entry_price']:.2f} "
                      f"RR:{sig['risk_reward']:.1f} "
                      f"Str:{sig.get('confluence_strength', 0):.0%}")

        print(f"{Fore.CYAN}╠{'═' * 68}╣{Style.RESET_ALL}")
        print(f"{Fore.CYAN}║{Style.RESET_ALL}  Press {Fore.RED}Ctrl+C{Style.RESET_ALL} to stop"
              f"{'':>40}")
        print(f"{Fore.CYAN}╚{'═' * 68}╝{Style.RESET_ALL}")
