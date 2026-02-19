import requests
import json
from datetime import datetime
from utils.logger import get_logger


class Notifier:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("Notifier")
        notif = config.get('notifications', {})
        self.telegram_token = notif.get('telegram_token', '')
        self.telegram_chat_id = notif.get('telegram_chat_id', '')
        self.discord_webhook = notif.get('discord_webhook', '')
        self.notify_signal = notif.get('notify_on_signal', True)
        self.notify_trade = notif.get('notify_on_trade', True)

    def is_configured(self):
        return bool(self.telegram_token and self.telegram_chat_id) or bool(self.discord_webhook)

    def send_signal(self, signal):
        if not self.notify_signal or not self.is_configured():
            return

        direction_emoji = '🟢' if signal['direction'] == 'long' else '🔴'
        grade = signal.get('entry_grade', 'N/A')

        msg = (
            f"🤖 *NEW SIGNAL*\n"
            f"━━━━━━━━━━━━━━━━━\n"
            f"{direction_emoji} *{signal['direction'].upper()}* `{signal['symbol']}`\n\n"
            f"💰 Entry: `{signal['entry_price']:.4f}`\n"
            f"🛑 SL: `{signal['stop_loss']:.4f}`\n"
            f"🎯 TP: `{signal['take_profit']:.4f}`\n"
            f"📊 RR: `{signal['risk_reward']:.2f}`\n"
            f"💪 Strength: `{signal.get('confluence_strength', 0):.0%}`\n"
            f"📝 Grade: `{grade}`\n"
        )

        if signal.get('ml_confidence'):
            msg += f"🧠 ML: `{signal['ml_confidence']:.0%}`\n"

        reasons = signal.get('reasons', [])
        if reasons:
            msg += f"\n📌 *Reasons:*\n"
            for r in reasons[:5]:
                msg += f"  • {r}\n"

        msg += f"\n⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

        self._send(msg)

    def send_trade_closed(self, trade):
        if not self.notify_trade or not self.is_configured():
            return

        pnl = trade.get('pnl', 0)
        emoji = "✅" if pnl > 0 else "❌"
        pnl_emoji = "📈" if pnl > 0 else "📉"

        msg = (
            f"{emoji} *TRADE CLOSED*\n"
            f"━━━━━━━━━━━━━━━━━\n"
            f"Symbol: `{trade['symbol']}`\n"
            f"Direction: `{trade['direction'].upper()}`\n"
            f"Entry: `{trade.get('entry_price', 0):.4f}`\n"
            f"Exit: `{trade.get('exit_price', 0):.4f}`\n"
            f"{pnl_emoji} PnL: `${pnl:.2f}` ({trade.get('pnl_pct', 0):.2f}%)\n"
            f"Reason: `{trade.get('reason', 'N/A')}`\n"
            f"\n⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

        self._send(msg)

    def send_daily_report(self, stats, equity=None):
        if not self.is_configured():
            return

        msg = (
            f"📊 *DAILY REPORT*\n"
            f"━━━━━━━━━━━━━━━━━\n"
            f"💰 Balance: `${stats.get('balance', 0):.2f}`\n"
            f"📈 Equity: `${equity:.2f}`\n" if equity else ""
            f"🔢 Trades: `{stats.get('total_trades', 0)}`\n"
            f"✅ Win Rate: `{stats.get('win_rate', 0):.1f}%`\n"
            f"💵 Total PnL: `${stats.get('total_pnl', 0):.2f}`\n"
            f"📉 Max DD: `{stats.get('max_drawdown_pct', 0):.2f}%`\n"
            f"📊 Sharpe: `{stats.get('sharpe_ratio', 0):.2f}`\n"
            f"\n⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

        self._send(msg)

    def send_alert(self, message, level="info"):
        if not self.is_configured():
            return

        emojis = {
            'info': 'ℹ️', 'warning': '⚠️',
            'error': '🚨', 'critical': '🔥'
        }

        msg = (
            f"{emojis.get(level, 'ℹ️')} *{level.upper()}*\n"
            f"━━━━━━━━━━━━━━━━━\n"
            f"{message}\n"
            f"\n⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
        )

        self._send(msg)

    def _send(self, message):
        if self.telegram_token and self.telegram_chat_id:
            self._send_telegram(message)
        if self.discord_webhook:
            self._send_discord(message)

    def _send_telegram(self, message):
        try:
            url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
            data = {
                'chat_id': self.telegram_chat_id,
                'text': message,
                'parse_mode': 'Markdown',
                'disable_web_page_preview': True
            }
            resp = requests.post(url, data=data, timeout=10)
            if resp.status_code != 200:
                self.logger.error(f"Telegram error: {resp.status_code}")
        except Exception as e:
            self.logger.error(f"Telegram: {e}")

    def _send_discord(self, message):
        try:
            clean = message.replace('*', '**').replace('`', '`')
            data = {'content': clean}
            resp = requests.post(self.discord_webhook, json=data, timeout=10)
            if resp.status_code not in (200, 204):
                self.logger.error(f"Discord error: {resp.status_code}")
        except Exception as e:
            self.logger.error(f"Discord: {e}")
