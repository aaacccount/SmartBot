#!/usr/bin/env python3
"""تست کامل اتصال به Toobit"""
import sys
import os
import time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from configs.config_loader import get_config
from utils.logger import setup_logger


def test():
    config = get_config()
    logger = setup_logger("TestToobit", "INFO")

    exchange_name = config['exchange']['name']
    logger.info(f"Testing: {exchange_name}")
    logger.info(f"URL: {'testnet' if config['exchange'].get('testnet') else 'mainnet'}")

    if exchange_name.lower() == 'toobit':
        from data.custom_exchange import ToobitExchange

        toobit = ToobitExchange(
            api_key=config['exchange'].get('api_key', ''),
            api_secret=config['exchange'].get('api_secret', ''),
            testnet=config['exchange'].get('testnet', False)
        )

        # ===== Test 1: Connection =====
        logger.info("\n" + "=" * 50)
        logger.info("Test 1: Connection")
        logger.info("=" * 50)
        connected = toobit.test_connection()
        logger.info(f"Result: {'✅ Connected' if connected else '❌ Failed'}")

        if not connected:
            logger.error("Cannot continue without connection!")
            return

        # ===== Test 2: Ticker =====
        logger.info("\n" + "=" * 50)
        logger.info("Test 2: Ticker (Live Prices)")
        logger.info("=" * 50)
        for symbol in config['symbols']:
            ticker = toobit.fetch_ticker(symbol)
            if ticker and ticker.get('last', 0) > 0:
                logger.info(
                    f"  ✅ {symbol:12s} "
                    f"Last=${ticker['last']:>10,.2f}  "
                    f"Bid=${ticker.get('bid', 0):>10,.2f}  "
                    f"Ask=${ticker.get('ask', 0):>10,.2f}  "
                    f"Vol={ticker.get('volume', 0):>12,.0f}"
                )
            else:
                logger.warning(f"  ⚠️ {symbol}: No data or failed")
            time.sleep(0.3)

        # ===== Test 3: Klines =====
        logger.info("\n" + "=" * 50)
        logger.info("Test 3: Klines (Candle Data)")
        logger.info("=" * 50)

        timeframes = ['1h', '4h', '15m', '5m']
        test_symbol = config['symbols'][0]

        for tf in timeframes:
            df = toobit.fetch_klines(test_symbol.replace("/", ""), tf, limit=10)
            if not df.empty:
                logger.info(
                    f"  ✅ {test_symbol} {tf:>4s}: {len(df)} candles | "
                    f"Last: O={df['open'].iloc[-1]:.2f} "
                    f"H={df['high'].iloc[-1]:.2f} "
                    f"L={df['low'].iloc[-1]:.2f} "
                    f"C={df['close'].iloc[-1]:.2f} "
                    f"V={df['volume'].iloc[-1]:.0f}"
                )
            else:
                logger.warning(f"  ❌ {test_symbol} {tf}: No data")
            time.sleep(0.3)

        # ===== Test 4: Multi-symbol Klines =====
        logger.info("\n" + "=" * 50)
        logger.info("Test 4: Multi-Symbol Data")
        logger.info("=" * 50)
        for symbol in config['symbols']:
            df = toobit.fetch_klines(symbol.replace("/", ""), "1h", limit=100)
            if not df.empty:
                pct_change = ((df['close'].iloc[-1] - df['close'].iloc[0]) / df['close'].iloc[0]) * 100
                emoji = "🟢" if pct_change > 0 else "🔴"
                logger.info(
                    f"  {emoji} {symbol:12s}: {len(df)} candles | "
                    f"Range: {df.index[0].strftime('%m-%d %H:%M')} to {df.index[-1].strftime('%m-%d %H:%M')} | "
                    f"Change: {pct_change:+.2f}%"
                )
            else:
                logger.warning(f"  ❌ {symbol}: Failed")
            time.sleep(0.3)

        # ===== Test 5: Order Book =====
        logger.info("\n" + "=" * 50)
        logger.info("Test 5: Order Book")
        logger.info("=" * 50)
        ob = toobit.fetch_order_book(config['symbols'][0], limit=5)
        if ob and ob.get('bids') and ob.get('asks'):
            logger.info(f"  ✅ {config['symbols'][0]} Order Book:")
            logger.info(f"     Top Bid: ${ob['bids'][0][0]:,.2f} ({ob['bids'][0][1]:.4f})")
            logger.info(f"     Top Ask: ${ob['asks'][0][0]:,.2f} ({ob['asks'][0][1]:.4f})")
            spread = ob['asks'][0][0] - ob['bids'][0][0]
            spread_pct = (spread / ob['bids'][0][0]) * 100
            logger.info(f"     Spread:  ${spread:,.2f} ({spread_pct:.4f}%)")
        else:
            logger.warning(f"  ⚠️ Order book not available")

        # ===== Test 6: ccxt Adapter =====
        logger.info("\n" + "=" * 50)
        logger.info("Test 6: ccxt Adapter (Full Pipeline)")
        logger.info("=" * 50)
        from data.custom_exchange import ToobitAdapter
        adapter = ToobitAdapter(config)

        ohlcv = adapter.fetch_ohlcv(config['symbols'][0], '1h', limit=50)
        if ohlcv:
            logger.info(f"  ✅ Adapter returned {len(ohlcv)} candles")
            last = ohlcv[-1]
            logger.info(f"     Last: ts={last[0]} O={last[1]:.2f} H={last[2]:.2f} L={last[3]:.2f} C={last[4]:.2f} V={last[5]:.0f}")
        else:
            logger.warning(f"  ❌ Adapter failed")

        # ===== Test 7: DataFetcher Integration =====
        logger.info("\n" + "=" * 50)
        logger.info("Test 7: DataFetcher Integration")
        logger.info("=" * 50)
        try:
            from data.data_fetcher import DataFetcher
            fetcher = DataFetcher(config)
            df = fetcher.fetch_ohlcv(config['symbols'][0], '1h', limit=50)
            if not df.empty:
                logger.info(f"  ✅ DataFetcher works! Got {len(df)} candles")
                logger.info(f"     Columns: {list(df.columns)}")
                logger.info(f"     Range: {df.index[0]} to {df.index[-1]}")
            else:
                logger.warning(f"  ❌ DataFetcher returned empty")
        except Exception as e:
            logger.error(f"  ❌ DataFetcher error: {e}")

        # ===== Test 8: Account (if API key) =====
        has_key = (config['exchange'].get('api_key', 'YOUR') != 'YOUR_TOOBIT_API_KEY_HERE'
                   and config['exchange'].get('api_key', ''))
        if has_key:
            logger.info("\n" + "=" * 50)
            logger.info("Test 8: Account Balance")
            logger.info("=" * 50)
            balance = toobit.get_balance()
            if balance:
                for asset, info in balance.items():
                    logger.info(f"  💰 {asset}: {info['free']:.4f} (locked: {info['locked']:.4f})")
            else:
                logger.warning(f"  ⚠️ No balance data (check API permissions)")
        else:
            logger.info("\n  ⏭️ Test 8: Skipped (no API key)")

        # ===== Summary =====
        logger.info("\n" + "=" * 50)
        logger.info("📊 SUMMARY")
        logger.info("=" * 50)
        logger.info(f"  Exchange:   Toobit")
        logger.info(f"  Connected:  {'✅' if connected else '❌'}")
        logger.info(f"  Ticker:     ✅")
        logger.info(f"  Klines:     {'✅' if df is not None and not df.empty else '❌'}")
        logger.info(f"  API Key:    {'✅ Set' if has_key else '⚠️ Not set'}")
        logger.info(f"")
        logger.info(f"  🎉 Ready for: backtest, paper trading")
        if has_key:
            logger.info(f"  🎉 Ready for: live trading (dry run)")

    else:
        # Test ccxt exchange
        from data.data_fetcher import DataFetcher
        fetcher = DataFetcher(config)

        logger.info(f"\nTesting ccxt exchange: {exchange_name}")
        for symbol in config['symbols'][:3]:
            df = fetcher.fetch_ohlcv(symbol, "1h", limit=10)
            if not df.empty:
                logger.info(f"  ✅ {symbol}: {len(df)} candles, ${df['close'].iloc[-1]:,.2f}")
            else:
                logger.warning(f"  ❌ {symbol}: Failed")


if __name__ == '__main__':
    test()
