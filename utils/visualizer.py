import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import os
from datetime import datetime


class Visualizer:
    def __init__(self, output_dir="backtest_results"):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.output_dir = os.path.join(base_dir, output_dir)
        os.makedirs(self.output_dir, exist_ok=True)

    def plot_equity_curve(self, equity_data, title="Equity Curve", filename=None):
        if not equity_data:
            return None

        fig, axes = plt.subplots(3, 1, figsize=(16, 12), gridspec_kw={'height_ratios': [3, 1, 1]})

        df = pd.DataFrame(equity_data)
        if 'timestamp' not in df.columns:
            return None
        
        dates = df['timestamp']
        equity = df['equity']

        # Equity
        axes[0].plot(dates, equity, color='#2196F3', linewidth=1.5, label='Equity')
        axes[0].fill_between(dates, equity, alpha=0.1, color='#2196F3')
        axes[0].set_title(title, fontsize=14, fontweight='bold')
        axes[0].set_ylabel('Equity ($)')
        axes[0].legend()
        axes[0].grid(True, alpha=0.3)

        # Drawdown
        peak = equity.cummax()
        drawdown = (equity - peak) / peak * 100
        axes[1].fill_between(dates, drawdown, color='#F44336', alpha=0.5)
        axes[1].set_ylabel('Drawdown (%)')
        axes[1].set_title('Drawdown', fontsize=11)
        axes[1].grid(True, alpha=0.3)

        # Returns
        if len(equity) > 1:
            returns = equity.pct_change().dropna()
            colors = ['#4CAF50' if r >= 0 else '#F44336' for r in returns]
            axes[2].bar(dates[1:], returns * 100, color=colors, alpha=0.7)
        axes[2].set_ylabel('Return (%)')
        axes[2].set_title('Period Returns', fontsize=11)
        axes[2].grid(True, alpha=0.3)

        plt.tight_layout()
        if filename is None:
            filename = f"equity_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = os.path.join(self.output_dir, filename)
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        return filepath

    def plot_strategy_comparison(self, trades):
        """مقایسه عملکرد استراتژی‌ها"""
        if not trades:
            return None

        df = pd.DataFrame(trades)
        if 'strategy' not in df.columns:
            df['strategy'] = 'unknown'

        strategies = df['strategy'].unique()
        
        fig, axes = plt.subplots(2, 2, figsize=(16, 10))
        
        # 1. Win Rate per Strategy
        win_rates = []
        labels = []
        for s in strategies:
            strat_trades = df[df['strategy'] == s]
            wins = len(strat_trades[strat_trades['pnl'] > 0])
            total = len(strat_trades)
            win_rates.append(wins / total * 100 if total > 0 else 0)
            labels.append(f"{s}\n({total})")
            
        axes[0, 0].bar(labels, win_rates, color='#4CAF50', alpha=0.7)
        axes[0, 0].set_title('Win Rate by Strategy (%)')
        axes[0, 0].set_ylim(0, 100)
        axes[0, 0].grid(axis='y', alpha=0.3)

        # 2. Avg PnL per Strategy
        avg_pnls = []
        for s in strategies:
            strat_trades = df[df['strategy'] == s]
            avg_pnls.append(strat_trades['pnl'].mean())
            
        colors = ['#4CAF50' if p >= 0 else '#F44336' for p in avg_pnls]
        axes[0, 1].bar(strategies, avg_pnls, color=colors, alpha=0.7)
        axes[0, 1].set_title('Avg PnL by Strategy ($)')
        axes[0, 1].grid(axis='y', alpha=0.3)

        # 3. Cumulative PnL
        for s in strategies:
            strat_trades = df[df['strategy'] == s].copy()
            strat_trades['cum_pnl'] = strat_trades['pnl'].cumsum()
            axes[1, 0].plot(range(len(strat_trades)), strat_trades['cum_pnl'], label=s, linewidth=2)
            
        axes[1, 0].set_title('Cumulative PnL Trend')
        axes[1, 0].legend()
        axes[1, 0].grid(True, alpha=0.3)

        # 4. TP Hits Distribution
        if 'reason' in df.columns:
            tp_counts = {'TP1': 0, 'TP2': 0, 'TP3': 0, 'SL': 0}
            for reason in df['reason']:
                reason = str(reason).upper()
                if 'TP1' in reason: tp_counts['TP1'] += 1
                elif 'TP2' in reason: tp_counts['TP2'] += 1
                elif 'TP3' in reason: tp_counts['TP3'] += 1
                elif 'STOP' in reason or 'SL' in reason: tp_counts['SL'] += 1
            
            axes[1, 1].pie(tp_counts.values(), labels=tp_counts.keys(), autopct='%1.1f%%',
                          colors=['#81C784', '#4CAF50', '#2E7D32', '#F44336'])
            axes[1, 1].set_title('Exit Reason Distribution')

        plt.tight_layout()
        filename = f"strategy_comparison_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        filepath = os.path.join(self.output_dir, filename)
        plt.savefig(filepath, dpi=150, bbox_inches='tight')
        plt.close()
        return filepath

    def generate_report(self, stats, trades, equity_data):
        eq_path = self.plot_equity_curve(equity_data)
        strat_path = self.plot_strategy_comparison(trades)
        
        report_path = os.path.join(self.output_dir, f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")

        with open(report_path, 'w') as f:
            f.write("=" * 60 + "\n")
            f.write("      SMART MONEY BOT - BACKTEST REPORT\n")
            f.write("=" * 60 + "\n\n")
            
            f.write("📊 GENERAL STATS:\n")
            f.write("-" * 30 + "\n")
            for key, val in stats.items():
                if isinstance(val, (int, float, str)):
                    f.write(f"  {key:30s}: {val}\n")
            
            f.write("\n🥇 FIRST TOUCH ANALYSIS:\n")
            f.write("-" * 30 + "\n")
            
            ft_trades = [t for t in trades if t.get('strategy') == 'first_touch']
            if ft_trades:
                wins = len([t for t in ft_trades if t['pnl'] > 0])
                wr = wins / len(ft_trades) * 100
                avg_win = np.mean([t['pnl'] for t in ft_trades if t['pnl'] > 0]) if wins > 0 else 0
                
                f.write(f"  First Touch Trades:           {len(ft_trades)}\n")
                f.write(f"  First Touch Win Rate:         {wr:.1f}%\n")
                f.write(f"  Avg First Touch Win:          ${avg_win:.2f}\n")
                
                # Grade analysis
                grades = {}
                for t in ft_trades:
                    g = t.get('ob_grade', 'Unknown')
                    if g not in grades: grades[g] = {'count': 0, 'wins': 0}
                    grades[g]['count'] += 1
                    if t['pnl'] > 0: grades[g]['wins'] += 1
                
                f.write("\n  Performance by Grade:\n")
                for g, data in sorted(grades.items()):
                    g_wr = data['wins'] / data['count'] * 100
                    f.write(f"    {g:3s}: {data['count']:3d} trades | WR: {g_wr:.1f}%\n")

            f.write("\n" + "=" * 60 + "\n")
            f.write(f"Charts saved to:\n  {eq_path}\n  {strat_path}\n")

        return report_path
