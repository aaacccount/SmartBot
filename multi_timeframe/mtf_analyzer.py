"""
╔══════════════════════════════════════════════════════════════╗
║                  MULTI TIMEFRAME ANALYZER                    ║
║   Full Smart Money + Volume Profile on ALL timeframes        ║
╚══════════════════════════════════════════════════════════════╝
"""

import pandas as pd
from typing import Dict, Any
from dataclasses import dataclass
from loguru import logger

from smart_money.market_structure import MarketStructureAnalyzer
from smart_money.bos_choch import BOSCHoCHDetector
from smart_money.order_blocks import OrderBlockDetector
from smart_money.fvg import FVGDetector
from smart_money.liquidity_pools import LiquidityAnalyzer
from smart_money.supply_demand import SupplyDemandDetector

from volume_profile.vpvr import VolumeProfileCalculator
from volume_profile.poc_vah_val import POCTracker

@dataclass
class MTFSignal:
    timeframe: str
    direction: str          # "long" / "short" / "neutral"
    strength: float         # 0-100
    entry_zone: tuple       # (low, high)
    sl_zone: tuple
    tp_zones: list          # [(price, label), ...]
    confluence_factors: list
    scenario_bull: str
    scenario_bear: str
    probability: float      # احتمال موفقیت پیش‌بینی شده

class MultiTimeframeAnalyzer:
    """
    تحلیل همزمان تمام تایم‌فریم‌ها
    خروجی نهایی: سیگنال یکپارچه با وزن‌دهی
    """

    def __init__(self):
        self.ms_analyzer = MarketStructureAnalyzer()
        self.bos_detector = BOSCHoCHDetector()
        self.ob_detector = OrderBlockDetector()
        self.fvg_detector = FVGDetector()
        self.liq_analyzer = LiquidityAnalyzer()
        self.sd_detector = SupplyDemandDetector()
        self.vp_calculator = VolumeProfileCalculator()
        self.poc_tracker = POCTracker()

        self.weights = settings.timeframe.weights

    def analyze_symbol(self, symbol: str, mtf_data: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """
        تحلیل کامل یک نماد در تمام تایم‌فریم‌ها
        """
        if not mtf_data:
            return {}

        result = {
            "symbol": symbol,
            "overall_bias": "neutral",
            "final_signal": None,
            "confluence_score": 0.0,
            "timeframes": {}
        }

        tf_scores = {}
        tf_signals = {}

        for tf, df in mtf_data.items():
            if df.empty or len(df) < 50:
                continue

            tf_result = self._analyze_single_tf(df, tf)
            tf_signals[tf] = tf_result["signal"]
            tf_scores[tf] = tf_result["score"]

            result["timeframes"][tf] = tf_result

        # ترکیب وزن‌دار
        weighted_score = sum(
            tf_scores.get(tf, 0) * self.weights.get(tf, 0)
            for tf in mtf_data.keys()
        )

        result["confluence_score"] = round(weighted_score, 2)

        # تصمیم نهایی
        if weighted_score >= 65:
            dominant_dir = self._get_dominant_direction(tf_signals)
            result["overall_bias"] = dominant_dir
            result["final_signal"] = self._build_final_signal(symbol, mtf_data, tf_signals, weighted_score)

        return result

    def _analyze_single_tf(self, df: pd.DataFrame, tf: str) -> Dict[str, Any]:
        score = 0.0
        factors = []
        direction = "neutral"

        # 1. Market Structure
        ms = self.ms_analyzer.analyze(df)
        if ms.bias == "bullish":
            score += 20
            factors.append("MS_BULLISH")
            direction = "long"
        elif ms.bias == "bearish":
            score += 20
            factors.append("MS_BEARISH")
            direction = "short"

        # 2. BOS/CHoCH
        bos = self.bos_detector.get_latest_break(df)
        if bos and bos.type == "BOS":
            score += 25 if bos.direction == direction else -15
            factors.append(f"BOS_{bos.direction.upper()}")

        # 3. Order Block
        ob = self.ob_detector.get_nearest_ob(df, "bullish" if direction == "long" else "bearish", df["close"].iloc[-1])
        if ob and ob.strength > 70:
            score += 18
            factors.append("STRONG_OB")

        # 4. FVG
        fvg = self.fvg_detector.get_nearest_fvg(df, "bullish" if direction == "long" else "bearish", df["close"].iloc[-1])
        if fvg and fvg.strength > 75:
            score += 15
            factors.append("FRESH_FVG")

        # 5. Volume Profile
        try:
            vp = self.vp_calculator.calculate(df.tail(200))
            price = df["close"].iloc[-1]
            if vp.val_price <= price <= vp.vah_price:
                score += 12
                factors.append("IN_VALUE_AREA")
            if abs(price - vp.poc_price) / price < 0.003:
                score += 20
                factors.append("AT_POC")
        except:
            pass

        score = min(score, 100)

        return {
            "timeframe": tf,
            "direction": direction,
            "score": round(score, 2),
            "factors": factors,
            "signal": direction if score >= 60 else "neutral"
        }

    def _get_dominant_direction(self, tf_signals: Dict[str, str]) -> str:
        votes = {"long": 0, "short": 0}
        for tf, sig in tf_signals.items():
            weight = self.weights.get(tf, 0.05)
            if sig == "long":
                votes["long"] += weight
            elif sig == "short":
                votes["short"] += weight
        return "long" if votes["long"] > votes["short"] else "short"

    def _build_final_signal(self, symbol: str, mtf_data: Dict[str, pd.DataFrame], tf_signals: Dict[str, str], score: float) -> MTFSignal:
        direction = "long" if sum(1 for s in tf_signals.values() if s == "long") > 2 else "short"
        price = mtf_data["1h"]["close"].iloc[-1] if "1h" in mtf_data else mtf_data[list(mtf_data.keys())[0]]["close"].iloc[-1]

        # تعیین ناحیه ورود از 15m یا 5m
        entry_tf = "15m" if "15m" in mtf_data else "5m"
        entry_df = mtf_data[entry_tf]
        ob = self.ob_detector.get_nearest_ob(entry_df, direction, price)
        entry_low = ob.bottom if ob and direction == "long" else ob.top if ob else price * 0.99
        entry_high = ob.top if ob and direction == "long" else ob.bottom if ob else price * 1.01

        # SL از نقدینگی یا OB قبلی
        liq = self.liq_analyzer.analyze(entry_df)
        sl = liq["nearest_ssl"].price if direction == "long" else liq["nearest_bsl"].price

        # TP از Liquidity هدف
        tp1 = liq["nearest_bsl"].price if direction == "long" else liq["nearest_ssl"].price

        return MTFSignal(
            timeframe="MTF",
            direction=direction,
            strength=score,
            entry_zone=(entry_low, entry_high),
            sl_zone=(sl - price * 0.002, sl + price * 0.002),
            tp_zones=[(tp1, "Liquidity Target"), (price + (price - sl) * 3, "RR 1:3")],
            confluence_factors=[f"{tf}:{sig}" for tf, sig in tf_signals.items()],
            scenario_bull="اگر بالای OB بماند → حرکت تا BSL بعدی",
            scenario_bear="اگر OB شکسته شود → برگشت به FVG قبلی",
            probability=min(score / 100 * 0.8 + 0.2, 0.95)
        )

