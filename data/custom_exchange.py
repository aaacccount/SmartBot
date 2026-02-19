"""
Toobit Exchange Custom Connector
"""
import requests
import hmac
import hashlib
import time
import json
import pandas as pd
from datetime import datetime
from utils.logger import get_logger


class ToobitExchange:
    def __init__(self, api_key="", api_secret="", testnet=False):
        self.logger = get_logger("Toobit")
        self.api_key = api_key
        self.api_secret = api_secret

        if testnet:
            self.base_url = "https://testnet-api.toobit.com"
        else:
            self.base_url = "https://api.toobit.com"

        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'X-BB-APIKEY': self.api_key
        })

        self.last_request_time = 0
        self.min_interval = 0.1

    def _sign(self, params):
        query_string = '&'.join([f"{k}={v}" for k, v in sorted(params.items())])
        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        return signature

    def _get_timestamp(self):
        return int(time.time() * 1000)

    def _rate_limit(self):
        now = time.time()
        elapsed = now - self.last_request_time
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self.last_request_time = time.time()

    def _public_request(self, endpoint, params=None):
        self._rate_limit()
        try:
            url = f"{self.base_url}{endpoint}"
            response = self.session.get(url, params=params, timeout=15)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            self.logger.error(f"Public request error: {e}")
            return None

    def _private_request(self, method, endpoint, params=None):
        self._rate_limit()
        if params is None:
            params = {}

        params['timestamp'] = self._get_timestamp()
        params['signature'] = self._sign(params)

        try:
            url = f"{self.base_url}{endpoint}"
            if method == 'GET':
                response = self.session.get(url, params=params, timeout=15)
            elif method == 'POST':
                response = self.session.post(url, json=params, timeout=15)
            elif method == 'DELETE':
                response = self.session.delete(url, params=params, timeout=15)
            else:
                return None

            response.raise_for_status()
            return response.json()
        except Exception as e:
            self.logger.error(f"Private request error: {e}")
            return None

    def fetch_klines(self, symbol, interval, limit=500, start_time=None):
        params = {
            'symbol': symbol.replace("/", ""),
            'interval': interval,
            'limit': min(limit, 1000)
        }
        if start_time:
            params['startTime'] = int(start_time * 1000) if start_time < 1e12 else int(start_time)

        data = self._public_request('/quote/v1/klines', params)

        if data is None:
            return pd.DataFrame()

        if isinstance(data, list):
            if len(data) == 0:
                return pd.DataFrame()

            if isinstance(data[0], list):
                df = pd.DataFrame(data)
                df = df.iloc[:, :6]
                df.columns = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
            elif isinstance(data[0], dict):
                df = pd.DataFrame(data)
                col_map = {}
                for col in df.columns:
                    cl = col.lower()
                    if cl in ('t', 'time', 'timestamp', 'opentime'):
                        col_map[col] = 'timestamp'
                    elif cl in ('o', 'open'):
                        col_map[col] = 'open'
                    elif cl in ('h', 'high'):
                        col_map[col] = 'high'
                    elif cl in ('l', 'low'):
                        col_map[col] = 'low'
                    elif cl in ('c', 'close'):
                        col_map[col] = 'close'
                    elif cl in ('v', 'vol', 'volume'):
                        col_map[col] = 'volume'
                df.rename(columns=col_map, inplace=True)
            else:
                self.logger.error(f"Unknown kline item format: {type(data[0])}")
                return pd.DataFrame()

        elif isinstance(data, dict) and 'data' in data:
            df = pd.DataFrame(data['data'])
        else:
            self.logger.error(f"Unknown kline format: {type(data)}")
            return pd.DataFrame()

        if df.empty:
            return df

        required = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        for col in required:
            if col not in df.columns:
                self.logger.error(f"Missing column: {col}, available: {list(df.columns)}")
                return pd.DataFrame()

        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df[col] = df[col].astype(float)

        df.set_index('timestamp', inplace=True)
        df = df[['open', 'high', 'low', 'close', 'volume']]
        df = df[~df.index.duplicated(keep='last')]
        df.sort_index(inplace=True)

        self.logger.info(f"Fetched {len(df)} klines for {symbol} {interval}")
        return df

    def fetch_ohlcv(self, symbol, timeframe, since=None, limit=500):
        tf_map = {
            '1m': '1m', '3m': '3m', '5m': '5m',
            '15m': '15m', '30m': '30m',
            '1h': '1h', '2h': '2h', '4h': '4h',
            '6h': '6h', '8h': '8h', '12h': '12h',
            '1d': '1d', '1w': '1w'
        }
        interval = tf_map.get(timeframe, timeframe)

        all_data = []
        start_time = since

        while True:
            df = self.fetch_klines(symbol, interval, limit=limit, start_time=start_time)
            if df.empty:
                break

            all_data.append(df)

            if len(df) < limit:
                break

            start_time = int(df.index[-1].timestamp() * 1000) + 1
            time.sleep(0.2)

        if all_data:
            result = pd.concat(all_data)
            result = result[~result.index.duplicated(keep='last')]
            result.sort_index(inplace=True)
            return result

        return pd.DataFrame()

    def fetch_ticker(self, symbol):
        params = {'symbol': symbol.replace("/", "")}
        data = self._public_request('/quote/v1/ticker/24hr', params)

        if data and isinstance(data, list) and len(data) > 0:
            ticker = data[0]
        elif data and isinstance(data, dict):
            ticker = data
        else:
            return None

        return {
            'symbol': symbol,
            'last': float(ticker.get('lastPrice', ticker.get('c', 0))),
            'bid': float(ticker.get('bestBidPrice', ticker.get('b', 0))),
            'ask': float(ticker.get('bestAskPrice', ticker.get('a', 0))),
            'high': float(ticker.get('highPrice', ticker.get('h', 0))),
            'low': float(ticker.get('lowPrice', ticker.get('l', 0))),
            'volume': float(ticker.get('volume', ticker.get('v', 0))),
            'timestamp': self._get_timestamp()
        }

    def fetch_order_book(self, symbol, limit=20):
        params = {
            'symbol': symbol.replace("/", ""),
            'limit': limit
        }
        data = self._public_request('/quote/v1/depth', params)

        if data:
            return {
                'bids': [[float(p), float(q)] for p, q in data.get('bids', [])],
                'asks': [[float(p), float(q)] for p, q in data.get('asks', [])],
                'timestamp': self._get_timestamp()
            }
        return None

    def get_balance(self):
        data = self._private_request('GET', '/api/v1/account')
        if data and 'balances' in data:
            balances = {}
            for b in data['balances']:
                asset = b.get('asset', '')
                free = float(b.get('free', 0))
                locked = float(b.get('locked', 0))
                if free + locked > 0:
                    balances[asset] = {
                        'free': free,
                        'locked': locked,
                        'total': free + locked
                    }
            return balances
        return {}

    def create_order(self, symbol, order_type, side, amount, price=None):
        params = {
            'symbol': symbol.replace("/", ""),
            'side': side.upper(),
            'type': order_type.upper(),
            'quantity': str(amount)
        }

        if order_type.upper() == 'LIMIT' and price:
            params['price'] = str(price)
            params['timeInForce'] = 'GTC'

        data = self._private_request('POST', '/api/v1/order', params)

        if data:
            return {
                'id': data.get('orderId', ''),
                'symbol': symbol,
                'type': order_type,
                'side': side,
                'amount': amount,
                'price': price or float(data.get('price', 0)),
                'status': data.get('status', 'unknown'),
                'timestamp': self._get_timestamp()
            }
        return None

    def cancel_order(self, symbol, order_id):
        params = {
            'symbol': symbol.replace("/", ""),
            'orderId': order_id
        }
        return self._private_request('DELETE', '/api/v1/order', params)

    def get_open_orders(self, symbol=None):
        params = {}
        if symbol:
            params['symbol'] = symbol.replace("/", "")
        return self._private_request('GET', '/api/v1/openOrders', params)

    def get_positions(self):
        data = self._private_request('GET', '/api/v1/futures/position')
        if data and isinstance(data, list):
            positions = []
            for p in data:
                if float(p.get('positionAmt', 0)) != 0:
                    positions.append({
                        'symbol': p.get('symbol', ''),
                        'side': 'long' if float(p.get('positionAmt', 0)) > 0 else 'short',
                        'size': abs(float(p.get('positionAmt', 0))),
                        'entry_price': float(p.get('entryPrice', 0)),
                        'unrealized_pnl': float(p.get('unrealizedProfit', 0)),
                        'leverage': int(p.get('leverage', 1))
                    })
            return positions
        return []

    def set_leverage(self, symbol, leverage):
        params = {
            'symbol': symbol.replace("/", ""),
            'leverage': leverage
        }
        return self._private_request('POST', '/api/v1/futures/leverage', params)

    def set_margin_type(self, symbol, margin_type='CROSSED'):
        params = {
            'symbol': symbol.replace("/", ""),
            'marginType': margin_type
        }
        return self._private_request('POST', '/api/v1/futures/marginType', params)

    def test_connection(self):
        try:
            data = self._public_request('/quote/v1/ping')
            if data is not None:
                self.logger.info("Toobit connection successful")
                return True
        except:
            pass

        try:
            data = self._public_request('/api/v1/ping')
            if data is not None:
                self.logger.info("Toobit connection successful")
                return True
        except:
            pass

        self.logger.error("Toobit connection failed")
        return False

    def get_exchange_info(self):
        return self._public_request('/api/v1/exchangeInfo')

    def get_server_time(self):
        data = self._public_request('/api/v1/time')
        if data:
            return data.get('serverTime', self._get_timestamp())
        return self._get_timestamp()


class ToobitAdapter:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("ToobitAdapter")
        self.exchange = ToobitExchange(
            api_key=config['exchange'].get('api_key', ''),
            api_secret=config['exchange'].get('api_secret', ''),
            testnet=config['exchange'].get('testnet', True)
        )
        self.rateLimit = 200

    def fetch_ohlcv(self, symbol, timeframe, since=None, limit=500):
        df = self.exchange.fetch_ohlcv(symbol, timeframe, since=since, limit=limit)
        if df.empty:
            return []

        ohlcv = []
        for idx, row in df.iterrows():
            ohlcv.append([
                int(idx.timestamp() * 1000),
                row['open'], row['high'], row['low'],
                row['close'], row['volume']
            ])
        return ohlcv

    def fetch_ticker(self, symbol):
        return self.exchange.fetch_ticker(symbol)

    def fetch_order_book(self, symbol, limit=20):
        return self.exchange.fetch_order_book(symbol, limit)

    def create_order(self, symbol, type, side, amount, price=None):
        return self.exchange.create_order(symbol, type, side, amount, price)

    def set_sandbox_mode(self, enabled):
        if enabled:
            self.exchange.base_url = "https://testnet-api.toobit.com"
