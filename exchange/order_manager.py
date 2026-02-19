"""
╔══════════════════════════════════════════════════════════════╗
║         ORDER MANAGER - مدیریت هوشمند سفارشات              ║
║   Smart Entry + Partial TP + Trailing Stop + SL Management  ║
╚══════════════════════════════════════════════════════════════╝
"""

import time
import uuid
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger

from exchange.toobit_client import ToobitClient, Order, Position, get_client
from config.settings import settings


# ═══════════════════════════════════════════════════════════
#   ENUMS & DATACLASSES
# ═══════════════════════════════════════════════════════════

class TradeStatus(Enum):
    PENDING    = "pending"
    OPEN       = "open"
    PARTIAL    = "partial"
    CLOSED     = "closed"
    CANCELLED  = "cancelled"
    SL_HIT     = "sl_hit"
    TP_HIT     = "tp_hit"

class TradeSide(Enum):
    LONG  = "long"
    SHORT = "short"


@dataclass
class TradeLevel:
    """یک سطح TP یا SL"""
    price: float
    qty_ratio: float    # نسبت کلوز (0.0 - 1.0)
    hit: bool = False
    order_id: str = ""


@dataclass
class Trade:
    """یک پوزیشن کامل با مدیریت هوشمند"""
    id: str
    symbol: str
    side: TradeSide
    entry_price: float
    qty: float
    remaining_qty: float
    sl: float
    tp_levels: List[TradeLevel]
    status: TradeStatus = TradeStatus.PENDING
    entry_order_id: str = ""
    sl_order_id: str = ""

    # آمار
    realized_pnl: float = 0.0
    fees: float = 0.0
    open_time: int = 0
    close_time: int = 0

    # تریلینگ
    trailing_active: bool = False
    trailing_stop: float = 0.0
    trailing_distance: float = 0.0

    # متا
    signal_strength: float = 0.0
    strategy: str = ""
    timeframe: str = ""
    notes: str = ""

    def __post_init__(self):
        if self.open_time == 0:
            self.open_time = int(time.time() * 1000)

    @property
    def risk_reward(self) -> float:
        if self.sl == 0 or not self.tp_levels:
            return 0
        risk = abs(self.entry_price - self.sl)
        reward = abs(self.tp_levels[-1].price - self.entry_price)
        return reward / (risk + 1e-10)

    @property
    def pnl_pct(self) -> float:
        return (self.realized_pnl / (self.entry_price * self.qty + 1e-10)) * 100

    @property
    def is_active(self) -> bool:
        return self.status in [TradeStatus.OPEN, TradeStatus.PARTIAL]


# ═══════════════════════════════════════════════════════════
#   ORDER MANAGER
# ═══════════════════════════════════════════════════════════

class OrderManager:
    """مدیریت هوشمند سفارشات"""

    def __init__(self, client: ToobitClient = None):
        self.client = client or get_client()
        self.trades: Dict[str, Trade] = {}
        self.cfg = settings.trading
        self._paper_mode = self.cfg.mode == "paper"

    # ═══════════════════════════════════════════════════════
    #   OPEN TRADE
    # ═══════════════════════════════════════════════════════

    def open_trade(
        self,
        symbol: str,
        side: str,              # "long" / "short"
        entry_price: float,
        qty: float,
        sl_price: float,
        tp_prices: List[float] = None,
        tp_ratios: List[float] = None,
        signal_strength: float = 0.0,
        strategy: str = "",
        timeframe: str = "",
        notes: str = ""
    ) -> Optional[Trade]:
        """باز کردن ترید جدید"""

        trade_side = TradeSide.LONG if side.lower() == "long" else TradeSide.SHORT

        # ─── TP levels پیش‌فرض ────────────────────────────
        if tp_prices is None:
            tp_prices = self._default_tps(entry_price, sl_price, trade_side)
        if tp_ratios is None:
            tp_ratios = [
                self.cfg.tp1_close_ratio,
                self.cfg.tp2_close_ratio,
                self.cfg.tp3_close_ratio
            ]

        # تطبیق طول لیست
        while len(tp_ratios) < len(tp_prices):
            tp_ratios.append(tp_ratios[-1])

        tp_levels = [
            TradeLevel(price=p, qty_ratio=r)
            for p, r in zip(tp_prices, tp_ratios)
        ]

        trade_id = str(uuid.uuid4())[:8]

        trade = Trade(
            id=trade_id,
            symbol=symbol,
            side=trade_side,
            entry_price=entry_price,
            qty=qty,
            remaining_qty=qty,
            sl=sl_price,
            tp_levels=tp_levels,
            signal_strength=signal_strength,
            strategy=strategy,
            timeframe=timeframe,
            notes=notes
        )

        # ─── اجرا ─────────────────────────────────────────
        if self._paper_mode:
            trade.status = TradeStatus.OPEN
            trade.entry_order_id = f"PAPER_{trade_id}"
            logger.info(f"📄 [PAPER] ترید {trade_id} باز شد: {symbol} {side} @ {entry_price}")
        else:
            success = self._execute_real_trade(trade)
            if not success:
                return None

        self.trades[trade_id] = trade
        return trade

    def _execute_real_trade(self, trade: Trade) -> bool:
        """اجرای ترید واقعی"""
        try:
            side_str = "BUY" if trade.side == TradeSide.LONG else "SELL"

            # تنظیم لوریج
            self.client.rest.set_leverage(trade.symbol, self.cfg.leverage)

            # ثبت سفارش ورود
            order = self.client.rest.place_order(
                symbol=trade.symbol,
                side=side_str,
                order_type="MARKET",
                qty=trade.qty,
                client_order_id=f"SM_{trade.id}"
            )
            trade.entry_order_id = order.order_id
            trade.status = TradeStatus.OPEN

            # ثبت SL
            sl_side = "SELL" if trade.side == TradeSide.LONG else "BUY"
            sl_order = self.client.rest.place_order(
                symbol=trade.symbol,
                side=sl_side,
                order_type="STOP_MARKET",
                qty=trade.qty,
                stop_price=trade.sl,
                reduce_only=True,
                client_order_id=f"SL_{trade.id}"
            )
            trade.sl_order_id = sl_order.order_id

            logger.success(f"✅ ترید {trade.id} اجرا شد: {trade.symbol}")
            return True

        except Exception as e:
            logger.error(f"❌ خطا در اجرای ترید {trade.id}: {e}")
            trade.status = TradeStatus.CANCELLED
            return False

    # ═══════════════════════════════════════════════════════
    #   CLOSE TRADE
    # ═══════════════════════════════════════════════════════

    def close_trade(
        self,
        trade_id: str,
        current_price: float,
        reason: str = "manual"
    ) -> bool:
        """بستن کامل ترید"""
        trade = self.trades.get(trade_id)
        if not trade or not trade.is_active:
            return False

        if self._paper_mode:
            pnl = self._calc_pnl(trade, current_price, trade.remaining_qty)
            trade.realized_pnl += pnl
        else:
            try:
                self.client.rest.close_position(
                    trade.symbol,
                    trade.side.value,
                    trade.remaining_qty
                )
            except Exception as e:
                logger.error(f"close_trade خطا: {e}")
                return False

        trade.remaining_qty = 0
        trade.close_time = int(time.time() * 1000)

        if reason == "sl":
            trade.status = TradeStatus.SL_HIT
        elif reason == "tp":
            trade.status = TradeStatus.TP_HIT
        else:
            trade.status = TradeStatus.CLOSED

        logger.info(
            f"🔒 ترید {trade_id} بسته شد | "
            f"PnL: {trade.realized_pnl:.2f} USDT | "
            f"دلیل: {reason}"
        )
        return True

    # ═══════════════════════════════════════════════════════
    #   PARTIAL CLOSE (TP HIT)
    # ═══════════════════════════════════════════════════════

    def check_and_execute_tps(
        self, trade_id: str, current_price: float
    ) -> List[str]:
        """چک کردن و اجرای TP‌ها"""
        trade = self.trades.get(trade_id)
        if not trade or not trade.is_active:
            return []

        actions = []

        for i, tp in enumerate(trade.tp_levels):
            if tp.hit:
                continue

            tp_hit = (
                (trade.side == TradeSide.LONG  and current_price >= tp.price) or
                (trade.side == TradeSide.SHORT and current_price <= tp.price)
            )

            if tp_hit:
                close_qty = round(trade.qty * tp.qty_ratio, 6)
                close_qty = min(close_qty, trade.remaining_qty)

                if close_qty <= 0:
                    continue

                pnl = self._calc_pnl(trade, current_price, close_qty)

                if self._paper_mode:
                    trade.realized_pnl += pnl
                    trade.remaining_qty -= close_qty
                    tp.hit = True
                else:
                    try:
                        side = "SELL" if trade.side == TradeSide.LONG else "BUY"
                        self.client.rest.place_order(
                            symbol=trade.symbol,
                            side=side,
                            order_type="MARKET",
                            qty=close_qty,
                            reduce_only=True
                        )
                        trade.realized_pnl += pnl
                        trade.remaining_qty -= close_qty
                        tp.hit = True
                    except Exception as e:
                        logger.error(f"TP{i+1} اجرا نشد: {e}")
                        continue

                action = f"✅ TP{i+1} hit @ {current_price:.4f} | Close: {close_qty:.4f} | PnL: +{pnl:.2f}$"
                actions.append(action)
                logger.success(f"🎯 {action}")

                # Move SL to breakeven after TP1
                if i == 0 and trade.entry_price != trade.sl:
                    old_sl = trade.sl
                    trade.sl = trade.entry_price
                    actions.append(f"🔒 SL به BE منتقل شد: {old_sl:.4f} → {trade.entry_price:.4f}")

                # وضعیت ترید
                if trade.remaining_qty <= 0:
                    trade.status = TradeStatus.TP_HIT
                    trade.close_time = int(time.time() * 1000)
                else:
                    trade.status = TradeStatus.PARTIAL

        return actions

    # ═══════════════════════════════════════════════════════
    #   TRAILING STOP
    # ═══════════════════════════════════════════════════════

    def update_trailing_stop(
        self, trade_id: str, current_price: float
    ) -> Optional[str]:
        """به‌روزرسانی تریلینگ استاپ"""
        trade = self.trades.get(trade_id)
        if not trade or not trade.is_active:
            return None

        if not self.cfg.trailing_stop:
            return None

        # فعال کردن trailing بعد از اولین TP
        if not trade.trailing_active:
            first_tp = next((t for t in trade.tp_levels if t.hit), None)
            if first_tp is None:
                return None
            trade.trailing_active = True
            trail_pct = self.cfg.trailing_stop_percent / 100
            if trade.side == TradeSide.LONG:
                trade.trailing_stop    = current_price * (1 - trail_pct)
                trade.trailing_distance = current_price * trail_pct
            else:
                trade.trailing_stop    = current_price * (1 + trail_pct)
                trade.trailing_distance = current_price * trail_pct

        # آپدیت trailing
        trail_pct = self.cfg.trailing_stop_percent / 100

        if trade.side == TradeSide.LONG:
            new_trail = current_price * (1 - trail_pct)
            if new_trail > trade.trailing_stop:
                trade.trailing_stop = new_trail
                return f"📈 Trailing SL: {trade.trailing_stop:.4f}"

            # SL hit
            if current_price <= trade.trailing_stop:
                self.close_trade(trade_id, current_price, "trailing_sl")
                return f"🛑 Trailing SL hit @ {current_price:.4f}"

        else:  # SHORT
            new_trail = current_price * (1 + trail_pct)
            if new_trail < trade.trailing_stop:
                trade.trailing_stop = new_trail
                return f"📉 Trailing SL: {trade.trailing_stop:.4f}"

            if current_price >= trade.trailing_stop:
                self.close_trade(trade_id, current_price, "trailing_sl")
                return f"🛑 Trailing SL hit @ {current_price:.4f}"

        return None

    # ═══════════════════════════════════════════════════════
    #   UTILS
    # ═══════════════════════════════════════════════════════

    def _calc_pnl(self, trade: Trade, current_price: float, qty: float) -> float:
        """محاسبه سود/زیان"""
        if trade.side == TradeSide.LONG:
            pnl = (current_price - trade.entry_price) * qty
        else:
            pnl = (trade.entry_price - current_price) * qty

        # کسر کارمزد
        fee = current_price * qty * self.cfg.__class__.__module__ and 0.001 or 0.001
        return pnl - fee

    def _default_tps(
        self,
        entry: float,
        sl: float,
        side: TradeSide
    ) -> List[float]:
        """TP‌های پیش‌فرض بر اساس RR"""
        risk = abs(entry - sl)

        if side == TradeSide.LONG:
            return [
                entry + risk * 1.5,   # TP1 - RR 1.5
                entry + risk * 2.5,   # TP2 - RR 2.5
                entry + risk * 4.0,   # TP3 - RR 4.0
            ]
        else:
            return [
                entry - risk * 1.5,
                entry - risk * 2.5,
                entry - risk * 4.0,
            ]

    def get_active_trades(self) -> List[Trade]:
        return [t for t in self.trades.values() if t.is_active]

    def get_trade_summary(self) -> dict:
        all_trades = list(self.trades.values())
        closed = [t for t in all_trades if not t.is_active]
        return {
            "total":    len(all_trades),
            "active":   len(self.get_active_trades()),
            "closed":   len(closed),
            "total_pnl": sum(t.realized_pnl for t in closed),
            "win_rate": len([t for t in closed if t.realized_pnl > 0]) / max(len(closed), 1) * 100
        }


# ─── Singleton ────────────────────────────────────────────
_manager_instance: Optional[OrderManager] = None

def get_order_manager() -> OrderManager:
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = OrderManager()
    return _manager_instance

