"""
╔══════════════════════════════════════════════════════════════╗
║           TOOBIT CLIENT - اتصال به صرافی                    ║
║   WebSocket + REST + Rate Limiter + Auto Reconnect          ║
╚══════════════════════════════════════════════════════════════╝
"""

import hmac
import hashlib
import time
import json
import asyncio
import aiohttp
import websocket
import threading
import requests
from typing import Dict, List, Optional, Callable, Any
from urllib.parse import urlencode
from loguru import logger
from dataclasses import dataclass
from collections import defaultdict
import queue


# ═══════════════════════════════════════════════════════════
#   DATA CLASSES
# ═══════════════════════════════════════════════════════════

@dataclass
class OrderBook:
    symbol: str
    bids: List[List[float]]
    asks: List[List[float]]
    timestamp: int

@dataclass
class Trade:
    symbol: str
    price: float
    qty: float
    side: str
    timestamp: int

@dataclass
class Kline:
    symbol: str
    timeframe: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    timestamp: int
    is_closed: bool = False

@dataclass
class Position:
    symbol: str
    side: str
    size: float
    entry_price: float
    unrealized_pnl: float
    leverage: int
    margin: float

@dataclass
class Order:
    order_id: str
    symbol: str
    side: str
    type: str
    price: float
    qty: float
    status: str
    filled_qty: float
    timestamp: int


# ═══════════════════════════════════════════════════════════
#   RATE LIMITER
# ═══════════════════════════════════════════════════════════

class RateLimiter:
    """کنترل نرخ درخواست‌ها"""

    def __init__(self, max_calls: int = 10, period: float = 1.0):
        self.max_calls = max_calls
        self.period = period
        self.calls = []
        self._lock = threading.Lock()

    def wait(self):
        with self._lock:
            now = time.time()
            # پاک کردن درخواست‌های قدیمی
            self.calls = [c for c in self.calls if now - c < self.period]
            if len(self.calls) >= self.max_calls:
                sleep_time = self.period - (now - self.calls[0])
                if sleep_time > 0:
                    time.sleep(sleep_time)
            self.calls.append(time.time())


# ═══════════════════════════════════════════════════════════
#   TOOBIT REST CLIENT
# ═══════════════════════════════════════════════════════════

class ToobitRESTClient:
    """کلاینت REST برای Toobit"""

    BASE_URL = "https://api.toobit.com"

    def __init__(self, api_key: str, api_secret: str):
        self.api_key = api_key
        self.api_secret = api_secret
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
            "X-BH-APIKEY": api_key,
        })
        self.rate_limiter = RateLimiter(max_calls=10, period=1.0)

    # ─── امضا ─────────────────────────────────────────────
    def _sign(self, params: dict) -> str:
        query = urlencode(params)
        signature = hmac.new(
            self.api_secret.encode("utf-8"),
            query.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        return signature

    def _timestamp(self) -> int:
        return int(time.time() * 1000)

    # ─── درخواست عمومی ────────────────────────────────────
    def _get(self, endpoint: str, params: dict = None, signed: bool = False) -> dict:
        self.rate_limiter.wait()
        params = params or {}

        if signed:
            params["timestamp"] = self._timestamp()
            params["signature"] = self._sign(params)

        try:
            url = f"{self.BASE_URL}{endpoint}"
            resp = self.session.get(url, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"GET {endpoint} خطا: {e}")
            raise

    def _post(self, endpoint: str, params: dict = None, signed: bool = True) -> dict:
        self.rate_limiter.wait()
        params = params or {}

        if signed:
            params["timestamp"] = self._timestamp()
            params["signature"] = self._sign(params)

        try:
            url = f"{self.BASE_URL}{endpoint}"
            resp = self.session.post(url, data=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"POST {endpoint} خطا: {e}")
            raise

    def _delete(self, endpoint: str, params: dict = None, signed: bool = True) -> dict:
        self.rate_limiter.wait()
        params = params or {}

        if signed:
            params["timestamp"] = self._timestamp()
            params["signature"] = self._sign(params)

        try:
            url = f"{self.BASE_URL}{endpoint}"
            resp = self.session.delete(url, params=params, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            logger.error(f"DELETE {endpoint} خطا: {e}")
            raise

    # ═══════════════════════════════════════════════════════
    #   MARKET DATA
    # ═══════════════════════════════════════════════════════

    def get_server_time(self) -> int:
        data = self._get("/openapi/v1/time")
        return data.get("serverTime", 0)

    def get_exchange_info(self) -> dict:
        return self._get("/openapi/v1/brokerInfo")

    def get_ticker(self, symbol: str) -> dict:
        return self._get("/openapi/quote/v1/ticker/24hr", {"symbol": symbol})

    def get_all_tickers(self) -> list:
        return self._get("/openapi/quote/v1/ticker/24hr")

    def get_orderbook(self, symbol: str, limit: int = 50) -> OrderBook:
        data = self._get("/openapi/quote/v1/depth", {
            "symbol": symbol,
            "limit": limit
        })
        return OrderBook(
            symbol=symbol,
            bids=[[float(b[0]), float(b[1])] for b in data.get("bids", [])],
            asks=[[float(a[0]), float(a[1])] for a in data.get("asks", [])],
            timestamp=data.get("time", 0)
        )

    def get_klines(
        self,
        symbol: str,
        interval: str,
        limit: int = 500,
        start_time: int = None,
        end_time: int = None
    ) -> List[Kline]:
        """
        دریافت کندل‌ها
        interval: 1, 5, 15, 30, 60, 240, D, W
        """
        params = {
            "symbol": symbol,
            "interval": interval,
            "limit": limit,
        }
        if start_time:
            params["startTime"] = start_time
        if end_time:
            params["endTime"] = end_time

        data = self._get("/openapi/quote/v1/klines", params)
        klines = []

        for k in data:
            klines.append(Kline(
                symbol=symbol,
                timeframe=interval,
                open=float(k[1]),
                high=float(k[2]),
                low=float(k[3]),
                close=float(k[4]),
                volume=float(k[5]),
                timestamp=int(k[0]),
            ))
        return klines

    def get_recent_trades(self, symbol: str, limit: int = 100) -> List[Trade]:
        data = self._get("/openapi/quote/v1/trades", {
            "symbol": symbol,
            "limit": limit
        })
        trades = []
        for t in data:
            trades.append(Trade(
                symbol=symbol,
                price=float(t["price"]),
                qty=float(t["qty"]),
                side="buy" if t.get("isBuyerMaker") else "sell",
                timestamp=int(t["time"])
            ))
        return trades

    def get_funding_rate(self, symbol: str) -> dict:
        """نرخ فاندینگ"""
        try:
            return self._get("/openapi/v1/fundingRate", {"symbol": symbol})
        except:
            return {}

    def get_open_interest(self, symbol: str) -> dict:
        """اوپن اینترست"""
        try:
            return self._get("/openapi/v1/openInterest", {"symbol": symbol})
        except:
            return {}

    # ═══════════════════════════════════════════════════════
    #   ACCOUNT
    # ═══════════════════════════════════════════════════════

    def get_account(self) -> dict:
        return self._get("/openapi/v1/account", signed=True)

    def get_balance(self) -> Dict[str, float]:
        """موجودی حساب"""
        data = self._get("/openapi/v1/account", signed=True)
        balances = {}
        for b in data.get("balances", []):
            if float(b.get("free", 0)) > 0 or float(b.get("locked", 0)) > 0:
                balances[b["asset"]] = {
                    "free": float(b.get("free", 0)),
                    "locked": float(b.get("locked", 0)),
                    "total": float(b.get("free", 0)) + float(b.get("locked", 0))
                }
        return balances

    def get_positions(self) -> List[Position]:
        """پوزیشن‌های باز"""
        try:
            data = self._get("/openapi/contract/v1/positions", signed=True)
            positions = []
            for p in data.get("positions", []):
                if float(p.get("positionAmt", 0)) != 0:
                    positions.append(Position(
                        symbol=p["symbol"],
                        side="long" if float(p["positionAmt"]) > 0 else "short",
                        size=abs(float(p["positionAmt"])),
                        entry_price=float(p.get("entryPrice", 0)),
                        unrealized_pnl=float(p.get("unrealizedProfit", 0)),
                        leverage=int(p.get("leverage", 1)),
                        margin=float(p.get("positionInitialMargin", 0))
                    ))
            return positions
        except Exception as e:
            logger.error(f"get_positions خطا: {e}")
            return []

    # ═══════════════════════════════════════════════════════
    #   ORDERS
    # ═══════════════════════════════════════════════════════

    def place_order(
        self,
        symbol: str,
        side: str,              # BUY / SELL
        order_type: str,        # LIMIT / MARKET / STOP_MARKET
        qty: float,
        price: float = None,
        stop_price: float = None,
        time_in_force: str = "GTC",
        reduce_only: bool = False,
        client_order_id: str = None
    ) -> Order:
        """ثبت سفارش"""

        params = {
            "symbol": symbol,
            "side": side.upper(),
            "type": order_type.upper(),
            "quantity": str(qty),
        }

        if price and order_type.upper() == "LIMIT":
            params["price"] = str(price)
            params["timeInForce"] = time_in_force

        if stop_price:
            params["stopPrice"] = str(stop_price)

        if reduce_only:
            params["reduceOnly"] = "true"

        if client_order_id:
            params["newClientOrderId"] = client_order_id

        data = self._post("/openapi/v1/order", params)

        return Order(
            order_id=str(data.get("orderId", "")),
            symbol=symbol,
            side=side,
            type=order_type,
            price=float(data.get("price", 0)),
            qty=float(data.get("origQty", qty)),
            status=data.get("status", "NEW"),
            filled_qty=float(data.get("executedQty", 0)),
            timestamp=int(data.get("transactTime", time.time() * 1000))
        )

    def cancel_order(self, symbol: str, order_id: str) -> dict:
        return self._delete("/openapi/v1/order", {
            "symbol": symbol,
            "orderId": order_id
        })

    def cancel_all_orders(self, symbol: str) -> dict:
        return self._delete("/openapi/v1/openOrders", {"symbol": symbol})

    def get_open_orders(self, symbol: str = None) -> List[Order]:
        params = {}
        if symbol:
            params["symbol"] = symbol
        data = self._get("/openapi/v1/openOrders", params, signed=True)
        orders = []
        for o in (data if isinstance(data, list) else []):
            orders.append(Order(
                order_id=str(o.get("orderId", "")),
                symbol=o.get("symbol", ""),
                side=o.get("side", ""),
                type=o.get("type", ""),
                price=float(o.get("price", 0)),
                qty=float(o.get("origQty", 0)),
                status=o.get("status", ""),
                filled_qty=float(o.get("executedQty", 0)),
                timestamp=int(o.get("time", 0))
            ))
        return orders

    def set_leverage(self, symbol: str, leverage: int) -> dict:
        return self._post("/openapi/contract/v1/leverage", {
            "symbol": symbol,
            "leverage": leverage
        })

    def close_position(self, symbol: str, side: str, qty: float) -> Order:
        """بستن پوزیشن"""
        close_side = "SELL" if side == "long" else "BUY"
        return self.place_order(
            symbol=symbol,
            side=close_side,
            order_type="MARKET",
            qty=qty,
            reduce_only=True
        )


# ═══════════════════════════════════════════════════════════
#   TOOBIT WEBSOCKET CLIENT
# ═══════════════════════════════════════════════════════════

class ToobitWSClient:
    """کلاینت WebSocket برای داده‌های لایو"""

    WS_URL = "wss://stream.toobit.com/quote/ws/v1"

    def __init__(self):
        self.ws = None
        self.callbacks: Dict[str, List[Callable]] = defaultdict(list)
        self._running = False
        self._thread = None
        self._reconnect_delay = 5
        self._subscriptions = []
        self.kline_buffer: Dict[str, Kline] = {}
        self._ping_thread = None

    def subscribe_kline(self, symbol: str, interval: str, callback: Callable):
        """اشتراک در کندل‌های لایو"""
        topic = f"kline_{interval}_{symbol}"
        self.callbacks[topic].append(callback)
        sub = {
            "symbol": symbol,
            "topic": "kline",
            "event": "sub",
            "params": {
                "klineType": interval,
                "realtimeInterval": "24h",
                "binary": False
            }
        }
        self._subscriptions.append(sub)
        if self.ws and self.ws.sock and self.ws.sock.connected:
            self.ws.send(json.dumps(sub))

    def subscribe_orderbook(self, symbol: str, callback: Callable):
        """اشتراک در اوردربوک"""
        topic = f"depth_{symbol}"
        self.callbacks[topic].append(callback)
        sub = {
            "symbol": symbol,
            "topic": "depth",
            "event": "sub",
            "params": {"binary": False}
        }
        self._subscriptions.append(sub)
        if self.ws and self.ws.sock and self.ws.sock.connected:
            self.ws.send(json.dumps(sub))

    def subscribe_trades(self, symbol: str, callback: Callable):
        """اشتراک در معاملات"""
        topic = f"trade_{symbol}"
        self.callbacks[topic].append(callback)
        sub = {
            "symbol": symbol,
            "topic": "trade",
            "event": "sub",
            "params": {"binary": False}
        }
        self._subscriptions.append(sub)
        if self.ws and self.ws.sock and self.ws.sock.connected:
            self.ws.send(json.dumps(sub))

    def _on_message(self, ws, message):
        try:
            data = json.loads(message)
            self._route_message(data)
        except Exception as e:
            logger.error(f"WS message parse error: {e}")

    def _route_message(self, data: dict):
        """مسیریابی پیام‌های WebSocket"""
        if not isinstance(data, dict):
            return

        symbol = data.get("symbol", "")
        topic = data.get("topic", "")

        # ─── کندل ─────────────────────────────────────────
        if topic == "kline":
            kline_data = data.get("data", {})
            if not kline_data:
                return

            kline_type = data.get("params", {}).get("klineType", "1")
            kline = Kline(
                symbol=symbol,
                timeframe=kline_type,
                open=float(kline_data.get("o", 0)),
                high=float(kline_data.get("h", 0)),
                low=float(kline_data.get("l", 0)),
                close=float(kline_data.get("c", 0)),
                volume=float(kline_data.get("v", 0)),
                timestamp=int(kline_data.get("t", 0)),
                is_closed=kline_data.get("confirm", False)
            )

            topic_key = f"kline_{kline_type}_{symbol}"
            for cb in self.callbacks.get(topic_key, []):
                try:
                    cb(kline)
                except Exception as e:
                    logger.error(f"Kline callback error: {e}")

        # ─── اوردربوک ─────────────────────────────────────
        elif topic == "depth":
            depth_data = data.get("data", {})
            if depth_data:
                ob = OrderBook(
                    symbol=symbol,
                    bids=[[float(b[0]), float(b[1])] for b in depth_data.get("b", [])],
                    asks=[[float(a[0]), float(a[1])] for a in depth_data.get("a", [])],
                    timestamp=int(data.get("timestamp", 0))
                )
                for cb in self.callbacks.get(f"depth_{symbol}", []):
                    try:
                        cb(ob)
                    except Exception as e:
                        logger.error(f"Depth callback error: {e}")

        # ─── ترید ─────────────────────────────────────────
        elif topic == "trade":
            trades_data = data.get("data", [])
            for t in trades_data:
                trade = Trade(
                    symbol=symbol,
                    price=float(t.get("p", 0)),
                    qty=float(t.get("q", 0)),
                    side="buy" if t.get("m") else "sell",
                    timestamp=int(t.get("T", 0))
                )
                for cb in self.callbacks.get(f"trade_{symbol}", []):
                    try:
                        cb(trade)
                    except Exception as e:
                        logger.error(f"Trade callback error: {e}")

    def _on_open(self, ws):
        logger.success("✅ WebSocket متصل شد")
        # ارسال تمام اشتراک‌ها
        for sub in self._subscriptions:
            ws.send(json.dumps(sub))

    def _on_error(self, ws, error):
        logger.error(f"❌ WebSocket خطا: {error}")

    def _on_close(self, ws, code, msg):
        logger.warning(f"⚠️ WebSocket قطع شد: {code} - {msg}")
        if self._running:
            logger.info(f"🔄 اتصال مجدد در {self._reconnect_delay} ثانیه...")
            time.sleep(self._reconnect_delay)
            self._connect()

    def _send_ping(self):
        """ارسال ping برای نگه داشتن اتصال"""
        while self._running:
            time.sleep(20)
            if self.ws and self.ws.sock and self.ws.sock.connected:
                try:
                    self.ws.send(json.dumps({"ping": int(time.time() * 1000)}))
                except:
                    pass

    def _connect(self):
        self.ws = websocket.WebSocketApp(
            self.WS_URL,
            on_open=self._on_open,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
        )
        self.ws.run_forever(ping_interval=30, ping_timeout=10)

    def start(self):
        """شروع WebSocket"""
        self._running = True
        self._thread = threading.Thread(target=self._connect, daemon=True)
        self._thread.start()

        self._ping_thread = threading.Thread(target=self._send_ping, daemon=True)
        self._ping_thread.start()

        logger.info("🚀 WebSocket شروع به کار کرد")

    def stop(self):
        """توقف WebSocket"""
        self._running = False
        if self.ws:
            self.ws.close()
        logger.info("⛔ WebSocket متوقف شد")


# ═══════════════════════════════════════════════════════════
#   MAIN TOOBIT CLIENT (ترکیب REST + WS)
# ═══════════════════════════════════════════════════════════

class ToobitClient:
    """کلاینت اصلی Toobit - ترکیب REST و WebSocket"""

    def __init__(self, api_key: str = "", api_secret: str = ""):
        self.rest = ToobitRESTClient(api_key, api_secret)
        self.ws = ToobitWSClient()
        self._initialized = False

    def initialize(self) -> bool:
        """راه‌اندازی کلاینت"""
        try:
            # تست اتصال
            server_time = self.rest.get_server_time()
            local_time = int(time.time() * 1000)
            diff = abs(server_time - local_time)

            if diff > 5000:
                logger.warning(f"⚠️ اختلاف زمان با سرور: {diff}ms")

            logger.success(f"✅ Toobit متصل شد | Server Time: {server_time}")
            self._initialized = True
            return True

        except Exception as e:
            logger.error(f"❌ خطا در اتصال به Toobit: {e}")
            return False

    def start_websocket(self):
        """شروع WebSocket"""
        self.ws.start()

    def stop(self):
        """توقف همه اتصالات"""
        self.ws.stop()


# ═══════════════════════════════════════════════════════════
#   SINGLETON
# ═══════════════════════════════════════════════════════════

_client_instance: Optional[ToobitClient] = None

def get_client(api_key: str = "", api_secret: str = "") -> ToobitClient:
    global _client_instance
    if _client_instance is None:
        from config.settings import settings
        _client_instance = ToobitClient(
            api_key=api_key or settings.exchange.api_key,
            api_secret=api_secret or settings.exchange.api_secret
        )
    return _client_instance

