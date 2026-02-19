import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from utils.logger import get_logger


class PerformanceTracker:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("PerfTracker")
        self.trades = []
        self.equity_curve = []
        self.daily_pnl = {}

    def add_trade(self, trade):
        self.trades.append(trade)

        exit_time = trade.get('exit_time')
        if exit_time:
            if isinstance(exit_time, str):
                try:
                    exit_time = pd.Timestamp(exit_time)
                except:
                    exit_time = datetime.now()
            day = exit_time.strftime('%Y-%m-%d') if hasattr(exit_time, 'strftime') else str(exit_time)[:10]
            self.daily_pnl.setdefault(day, 0)
            self.daily_pnl[day] += trade.get('pnl', 0)

    def add_equity_point(self, timestamp, equity, balance=None):
        self.equity_curve.append({
            'timestamp': timestamp,
            'equity': equity,
            'balance': balance or equity
        })

    def get_advanced_stats(self, initial_balance=10000):
        if not self.trades:
            return {'total_trades': 0, 'message': 'No trades'}

        pnls = np.array([t.get('pnl', 0) for t in self.trades])
        wins = pnls[pnls > 0]
        losses = pnls[pnls <= 0]

        equities = np.array([e['equity'] for e in self.equity_curve]) if self.equity_curve else np.array(
            [initial_balance])

        stats = {}

        stats['total_trades'] = len(pnls)
        stats['wins'] = len(wins)
        stats['losses'] = len(losses)
        stats['win_rate'] = len(wins) / len(pnls) * 100 if len(pnls) > 0 else 0
        stats['total_pnl'] = float(np.sum(pnls))
        stats['total_return_pct'] = (stats['total_pnl'] / initial_balance) * 100
        stats['avg_pnl'] = float(np.mean(pnls))
        stats['median_pnl'] = float(np.median(pnls))
        stats['std_pnl'] = float(np.std(pnls))
        stats['avg_win'] = float(np.mean(wins)) if len(wins) > 0 else 0
        stats['avg_loss'] = float(np.mean(losses)) if len(losses) > 0 else 0
        stats['largest_win'] = float(np.max(wins)) if len(wins) > 0 else 0
        stats['largest_loss'] = float(np.min(losses)) if len(losses) > 0 else 0

        stats['profit_factor'] = abs(np.sum(wins)) / abs(np.sum(losses)) if len(
            losses) > 0 and np.sum(losses) != 0 else float('inf')
        stats['expectancy'] = float(np.mean(pnls))
        stats['expectancy_per_dollar'] = stats['expectancy'] / initial_balance * 100
        stats['payoff_ratio'] = abs(stats['avg_win']) / abs(stats['avg_loss']) if stats['avg_loss'] != 0 else float(
            'inf')

        peak = np.maximum.accumulate(equities)
        drawdown = np.where(peak > 0, (peak - equities) / peak, 0)
        stats['max_drawdown_pct'] = float(np.max(drawdown)) * 100
        stats['avg_drawdown_pct'] = float(np.mean(drawdown)) * 100

        dd_periods = []
        in_dd = False
        dd_start = 0
        for i, dd in enumerate(drawdown):
            if dd > 0 and not in_dd:
                in_dd = True
                dd_start = i
            elif dd == 0 and in_dd:
                in_dd = False
                dd_periods.append(i - dd_start)
        stats['avg_dd_duration'] = np.mean(dd_periods) if dd_periods else 0
        stats['max_dd_duration'] = max(dd_periods) if dd_periods else 0

        win_streak = 0
        loss_streak = 0
        max_win_streak = 0
        max_loss_streak = 0
        current_streak = 0
        current_type = None

        for pnl in pnls:
            if pnl > 0:
                if current_type == 'win':
                    current_streak += 1
                else:
                    current_streak = 1
                    current_type = 'win'
                max_win_streak = max(max_win_streak, current_streak)
            else:
                if current_type == 'loss':
                    current_streak += 1
                else:
                    current_streak = 1
                    current_type = 'loss'
                max_loss_streak = max(max_loss_streak, current_streak)

        stats['max_win_streak'] = max_win_streak
        stats['max_loss_streak'] = max_loss_streak

        if len(pnls) > 1:
            returns = pnls / initial_balance
            stats['sharpe_ratio'] = float(np.mean(returns) / (np.std(returns) + 1e-10) * np.sqrt(252))

            downside_returns = returns[returns < 0]
            stats['sortino_ratio'] = float(
                np.mean(returns) / (np.std(downside_returns) + 1e-10) * np.sqrt(252)) if len(
                downside_returns) > 0 else float('inf')

            annual_return = stats['total_return_pct'] / 100
            stats['calmar_ratio'] = annual_return / (
                        stats['max_drawdown_pct'] / 100) if stats['max_drawdown_pct'] > 0 else float('inf')
        else:
            stats['sharpe_ratio'] = 0
            stats['sortino_ratio'] = 0
            stats['calmar_ratio'] = 0

        symbol_stats = {}
        for t in self.trades:
            sym = t.get('symbol', 'Unknown')
            if sym not in symbol_stats:
                symbol_stats[sym] = {'trades': 0, 'wins': 0, 'pnl': 0, 'pnls': []}
            symbol_stats[sym]['trades'] += 1
            symbol_stats[sym]['pnl'] += t.get('pnl', 0)
            symbol_stats[sym]['pnls'].append(t.get('pnl', 0))
            if t.get('pnl', 0) > 0:
                symbol_stats[sym]['wins'] += 1

        for sym in symbol_stats:
            s = symbol_stats[sym]
            s['win_rate'] = s['wins'] / s['trades'] * 100 if s['trades'] > 0 else 0
            s['avg_pnl'] = np.mean(s['pnls'])
            del s['pnls']

        stats['per_symbol'] = symbol_stats

        long_trades = [t for t in self.trades if t.get('direction') == 'long']
        short_trades = [t for t in self.trades if t.get('direction') == 'short']
        stats['long_trades'] = len(long_trades)
        stats['short_trades'] = len(short_trades)
        stats['long_win_rate'] = len(
            [t for t in long_trades if t.get('pnl', 0) > 0]) / len(long_trades) * 100 if long_trades else 0
        stats['short_win_rate'] = len(
            [t for t in short_trades if t.get('pnl', 0) > 0]) / len(short_trades) * 100 if short_trades else 0
        stats['long_pnl'] = sum(t.get('pnl', 0) for t in long_trades)
        stats['short_pnl'] = sum(t.get('pnl', 0) for t in short_trades)

        reason_stats = {}
        for t in self.trades:
            reason = t.get('reason', 'unknown')
            if reason not in reason_stats:
                reason_stats[reason] = {'count': 0, 'pnl': 0}
            reason_stats[reason]['count'] += 1
            reason_stats[reason]['pnl'] += t.get('pnl', 0)
        stats['per_reason'] = reason_stats

        if self.daily_pnl:
            daily_vals = list(self.daily_pnl.values())
            stats['profitable_days'] = len([d for d in daily_vals if d > 0])
            stats['losing_days'] = len([d for d in daily_vals if d <= 0])
            stats['best_day'] = max(daily_vals)
            stats['worst_day'] = min(daily_vals)
            stats['avg_daily_pnl'] = np.mean(daily_vals)

        return stats

    def print_report(self, stats=None, initial_balance=10000):
        if stats is None:
            stats = self.get_advanced_stats(initial_balance)

        if stats.get('total_trades', 0) == 0:
            self.logger.info("No trades to report")
            return

        self.logger.info("\n" + "=" * 70)
        self.logger.info("  📊 ADVANCED PERFORMANCE REPORT")
        self.logger.info("=" * 70)

        sections = {
            '📈 Overview': [
                'total_trades', 'wins', 'losses', 'win_rate',
                'total_pnl', 'total_return_pct'
            ],
            '💰 PnL Analysis': [
                'avg_pnl', 'median_pnl', 'avg_win', 'avg_loss',
                'largest_win', 'largest_loss', 'profit_factor', 'payoff_ratio'
            ],
            '⚠️ Risk Metrics': [
                'max_drawdown_pct', 'avg_drawdown_pct',
                'sharpe_ratio', 'sortino_ratio', 'calmar_ratio'
            ],
            '🔥 Streaks': [
                'max_win_streak', 'max_loss_streak'
            ],
            '↕️ Direction Analysis': [
                'long_trades', 'short_trades',
                'long_win_rate', 'short_win_rate',
                'long_pnl', 'short_pnl'
            ]
        }

        for section_name, keys in sections.items():
            self.logger.info(f"\n  {section_name}")
            self.logger.info("  " + "-" * 45)
            for key in keys:
                val = stats.get(key, 'N/A')
                if isinstance(val, float):
                    if 'pct' in key or 'rate' in key or 'return' in key:
                        val = f"{val:.2f}%"
                    elif 'ratio' in key or 'factor' in key:
                        val = f"{val:.3f}"
                    else:
                        val = f"${val:.2f}"
                self.logger.info(f"    {key:30s}: {val}")

        if 'per_symbol' in stats:
            self.logger.info(f"\n  🪙 Per Symbol")
            self.logger.info("  " + "-" * 45)
            for sym, data in stats['per_symbol'].items():
                self.logger.info(
                    f"    {sym:15s}: {data['trades']} trades | "
                    f"WR: {data['win_rate']:.0f}% | "
                    f"PnL: ${data['pnl']:.2f} | "
                    f"Avg: ${data['avg_pnl']:.2f}"
                )

        if 'per_reason' in stats:
            self.logger.info(f"\n  📋 Exit Reasons")
            self.logger.info("  " + "-" * 45)
            for reason, data in stats['per_reason'].items():
                self.logger.info(f"    {reason:20s}: {data['count']} trades | PnL: ${data['pnl']:.2f}")

        if 'profitable_days' in stats:
            self.logger.info(f"\n  📅 Daily Stats")
            self.logger.info("  " + "-" * 45)
            self.logger.info(f"    {'Profitable days':30s}: {stats['profitable_days']}")
            self.logger.info(f"    {'Losing days':30s}: {stats['losing_days']}")
            self.logger.info(f"    {'Best day':30s}: ${stats['best_day']:.2f}")
            self.logger.info(f"    {'Worst day':30s}: ${stats['worst_day']:.2f}")

        self.logger.info("\n" + "=" * 70)

    def get_monthly_stats(self):
        """آمار ماهانه"""
        if not self.trades:
            return {}

        monthly = {}
        for t in self.trades:
            exit_time = t.get('exit_time')
            if not exit_time:
                continue
            if hasattr(exit_time, 'strftime'):
                month = exit_time.strftime('%Y-%m')
            else:
                month = str(exit_time)[:7]

            if month not in monthly:
                monthly[month] = {'trades': 0, 'wins': 0, 'pnl': 0}
            monthly[month]['trades'] += 1
            monthly[month]['pnl'] += t.get('pnl', 0)
            if t.get('pnl', 0) > 0:
                monthly[month]['wins'] += 1

        for m in monthly:
            t = monthly[m]['trades']
            monthly[m]['win_rate'] = monthly[m]['wins'] / t * 100 if t > 0 else 0

        return monthly

