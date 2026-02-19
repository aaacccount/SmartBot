import time
from collections import defaultdict


class BacktestEngine:
    def __init__(self, config, data, ml_model=None):
        self.config = config
        self.data = data
        self.ml_model = ml_model
        self.stats = defaultdict(int)

    def run(self):
        start_time = time.time()

        total_candles = sum(len(df) for df in self.data.values())
        processed = 0

        print(f"\n🔎 Total candles to process: {total_candles}\n")

        for key, df in self.data.items():
            symbol, timeframe = key

            print(f"📊 Processing {symbol} [{timeframe}]")

            # فقط یک بار تبدیل به لیست (سریع‌تر از iloc)
            rows = df.itertuples()

            for row in rows:
                processed += 1

                signal = self.generate_signal(row)

                if signal:
                    self.execute_trade(signal)

                # Progress ساده و سبک
                if processed % 500 == 0:
                    pct = (processed / total_candles) * 100
                    print(f"⏳ {pct:.1f}%")

        duration = time.time() - start_time

        print("\n══════════════════════════════")
        print(f"✅ Done in {duration:.2f} sec")
        print(f"📈 Trades: {self.stats['trades']}")
        print("══════════════════════════════\n")

        return self.stats

    def generate_signal(self, row):
        """
        اینجا ساده نگه داشتیم.
        اگر ML فعال باشه استفاده میشه.
        """

        if self.ml_model and self.config.get("ml", {}).get("enabled", False):
            features = [row.close]  # مثال ساده
            prediction = self.ml_model.predict([features])[0]

            if prediction == 1:
                return {"type": "buy", "price": row.close}

        # مثال ساده بدون ML
        if row.close > row.open:
            return {"type": "buy", "price": row.close}

        return None

    def execute_trade(self, signal):
        self.stats["trades"] += 1
