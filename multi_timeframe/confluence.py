"""
╔══════════════════════════════════════════════════════════════╗
║                   CONFLUENCE SCORING ENGINE                   ║
║   Final Decision Maker - Only signals ≥ 65/100 go to Telegram║
╚══════════════════════════════════════════════════════════════╝
"""

from typing import Dict, Any
from config.settings import settings

class ConfluenceEngine:
    """
    موتور نهایی تصمیم‌گیری
    فقط سیگنال‌هایی با امتیاز ≥ ۶۵ ارسال می‌شوند
    """

    THRESHOLD = 65.0
    MIN_TF_CONFIRM = 3  # حداقل ۳ تایم‌فریم باید موافق باشند

    @staticmethod
    def evaluate(analysis_result: Dict[str, Any]) -> bool:
        if analysis_result["confluence_score"] < ConfluenceEngine.THRESHOLD:
            return False

        agreeing_tfs = sum(1 for tf in analysis_result["timeframes"].values()
                          if tf["score"] >= 60)

        if agreeing_tfs < ConfluenceEngine.MIN_TF_CONFIRM:
            return False

        # فیلتر رژیم بازار - در رنج سیگنال نده
        regime_1d = analysis_result["timeframes"].get("1d", {})
        if regime_1d.get("signal", "neutral") == "neutral":
            return False

        return True

    @staticmethod
    def get_signal_strength(score: float) -> str:
        if score >= 90: return "★★★★★ VERY STRONG"
        if score >= 80: return "★★★★ STRONG"
        if score >= 70: return "★★★ GOOD"
        if score >= 65: return "★★ MODERATE"
        return "★ WEAK"

