"""پچ Backtest Engine برای First Touch + Partial TP SL management"""
import os

path = os.path.join(os.path.dirname(__file__), 'backtest_engine.py')
with open(path, 'r') as f:
    content = f.read()

if 'partial_tp_sl_update' not in content:
    # اضافه کردن SL update بعد از TP hit
    old = """            # Partial TP check
            for sym in list(self.portfolio.positions.keys()):
                if sym in current_prices and sym in self.tp_levels:
                    pos = self.portfolio.positions[sym]
                    actions = self.partial_tp.check_hits(
                        pos, current_prices[sym], self.tp_levels[sym]
                    )"""

    new = """            # Partial TP check + SL adjustment (partial_tp_sl_update)
            for sym in list(self.portfolio.positions.keys()):
                if sym in current_prices and sym in self.tp_levels:
                    pos = self.portfolio.positions[sym]
                    actions, new_sl = self.partial_tp.check_hits(
                        pos, current_prices[sym], self.tp_levels[sym]
                    )

                    # Update SL based on TP hits
                    if new_sl is not None:
                        if pos['direction'] == 'long' and new_sl > pos['stop_loss']:
                            pos['stop_loss'] = new_sl
                        elif pos['direction'] == 'short' and new_sl < pos['stop_loss']:
                            pos['stop_loss'] = new_sl"""

    content = content.replace(old, new)

    # First Touch strategy info in trade
    old_exec = """    def execute_trade(self, signal, timestamp=None):
        position = self.portfolio.open_position(
            symbol=signal['symbol'],
            direction=signal['direction'],
            entry_price=signal['entry_price'],
            size=signal['position_size'],
            stop_loss=signal['stop_loss'],
            take_profit=signal['take_profit'],
            timestamp=timestamp
        )

        if position and self.partial_tp.enabled:
            self.tp_levels[signal['symbol']] = self.partial_tp.calculate_tp_levels(
                signal['entry_price'], signal['stop_loss'], signal['direction']
            )"""

    new_exec = """    def execute_trade(self, signal, timestamp=None):
        # Apply First Touch size multiplier
        size = signal['position_size']
        multiplier = signal.get('size_multiplier', 1.0)
        if multiplier != 1.0:
            size *= multiplier
            self.logger.debug(f"First Touch size: {multiplier:.1f}x = {size:.6f}")

        position = self.portfolio.open_position(
            symbol=signal['symbol'],
            direction=signal['direction'],
            entry_price=signal['entry_price'],
            size=size,
            stop_loss=signal['stop_loss'],
            take_profit=signal['take_profit'],
            timestamp=timestamp
        )

        if position and self.partial_tp.enabled:
            strategy = signal.get('strategy', 'normal')
            self.tp_levels[signal['symbol']] = self.partial_tp.calculate_tp_levels(
                signal['entry_price'], signal['stop_loss'], signal['direction'],
                strategy=strategy
            )

            if strategy == 'first_touch':
                self.logger.info(
                    f"  🥇 First Touch Trade: {signal['symbol']} "
                    f"Grade={signal.get('ob_grade', '?')} "
                    f"Size={multiplier:.1f}x"
                )"""

    content = content.replace(old_exec, new_exec)

    with open(path, 'w') as f:
        f.write(content)

    print("✅ Backtest Engine patched for First Touch!")
else:
    print("✅ Backtest Engine already patched")
