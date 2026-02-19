import os

path = os.path.join(os.path.dirname(__file__), 'backtest_engine.py')
with open(path, 'r') as f:
    content = f.read()

if 'progressCallback' not in content:
    # 1. Add callback variable
    old_init = "self.tp_levels = {}"
    new_init = """self.tp_levels = {}
        self.progressCallback = None  # UI Hook"""
    content = content.replace(old_init, new_init)

    # 2. Add update logic inside loop
    old_loop_end = "self.perf_tracker.add_equity_point(timestamp, equity, self.portfolio.balance)"
    new_loop_end = """self.perf_tracker.add_equity_point(timestamp, equity, self.portfolio.balance)
            
            # UI Update Hook
            if self.progressCallback:
                stats = {
                    'total_trades': len(self.closed_trades),
                    'wins': len([t for t in self.closed_trades if t['pnl'] > 0]),
                    'losses': len([t for t in self.closed_trades if t['pnl'] <= 0]),
                    'tp1_hits': len([t for t in self.closed_trades if 'TP1' in t.get('reason', '')]),
                    'tp2_hits': len([t for t in self.closed_trades if 'TP2' in t.get('reason', '')]),
                    'sl_hits': len([t for t in self.closed_trades if 'Stop' in t.get('reason', '')])
                }
                # Estimate current progress index
                self.progressCallback(step, stats)"""
    content = content.replace(old_loop_end, new_loop_end)

    with open(path, 'w') as f:
        f.write(content)
    print("✅ Backtest Engine patched for UI!")
else:
    print("✅ Engine already patched")
