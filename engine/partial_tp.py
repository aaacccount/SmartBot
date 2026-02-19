from utils.logger import get_logger


class PartialTakeProfit:
    def __init__(self, config):
        self.config = config
        self.logger = get_logger("PartialTP")
        self.enabled = config.get("partial_tp", {}).get("enabled", True)

        default_levels = [
            {"risk_multiple": 1.0, "close_pct": 0.50},
            {"risk_multiple": 2.0, "close_pct": 0.30},
            {"risk_multiple": 3.0, "close_pct": 0.20},
        ]
        self.tp_config = config.get("partial_tp", {}).get("levels", default_levels)

        self.ft_levels = [
            {"risk_multiple": 0.75, "close_pct": 0.40},
            {"risk_multiple": 1.50, "close_pct": 0.35},
            {"risk_multiple": 2.50, "close_pct": 0.25},
        ]

    def calculate_tp_levels(self, entry_price, stop_loss, direction, strategy="normal"):
        risk = abs(entry_price - stop_loss)
        if risk == 0:
            return []

        levels_config = self.ft_levels if strategy == "first_touch" else self.tp_config

        levels = []
        for tp in levels_config:
            if direction == "long":
                price = entry_price + (risk * tp["risk_multiple"])
            else:
                price = entry_price - (risk * tp["risk_multiple"])

            levels.append({
                "name": f"TP{len(levels) + 1}",
                "price": price,
                "close_pct": tp["close_pct"],
                "risk_multiple": tp["risk_multiple"],
                "hit": False
            })

        return levels

    def check_hits(self, position, current_price, tp_levels):
        """
        Returns: (actions, new_sl)
        actions: لیست partial close ها
        new_sl: SL جدید یا None
        """
        if not self.enabled:
            return [], None

        actions = []
        new_sl = None
        entry = position["entry_price"]
        direction = position["direction"]

        for tp in tp_levels:
            if tp["hit"]:
                continue

            hit = False
            if direction == "long" and current_price >= tp["price"]:
                hit = True
            elif direction == "short" and current_price <= tp["price"]:
                hit = True

            if hit:
                tp["hit"] = True

                already_closed = sum(
                    t["close_pct"] for t in tp_levels
                    if t["hit"] and t != tp
                )
                remaining_pct = max(0, 1.0 - already_closed)
                close_size = position["size"] * min(tp["close_pct"], remaining_pct)

                if close_size > 0:
                    actions.append({
                        "type": "partial_close",
                        "tp_name": tp["name"],
                        "price": tp["price"],
                        "size": close_size,
                        "pct": tp["close_pct"],
                        "risk_multiple": tp["risk_multiple"]
                    })

                    self.logger.info(
                        f"{tp['name']} hit @ {tp['price']:.4f} | "
                        f"Close {tp['close_pct']*100:.0f}% | "
                        f"{tp['risk_multiple']}R"
                    )

                # آپدیت SL بعد از هر TP
                rm = tp["risk_multiple"]
                if rm >= 1.0:
                    if direction == "long":
                        new_sl = entry * 1.001
                    else:
                        new_sl = entry * 0.999

                if rm >= 2.0:
                    tp1 = next((t for t in tp_levels if t["risk_multiple"] <= 1.0), None)
                    if tp1:
                        new_sl = tp1["price"]

                if rm >= 3.0:
                    tp2 = next((t for t in tp_levels if 1.0 < t["risk_multiple"] <= 2.0), None)
                    if tp2:
                        new_sl = tp2["price"]

        return actions, new_sl

    def get_status(self, tp_levels):
        total_closed = sum(tp["close_pct"] for tp in tp_levels if tp["hit"])
        hits = sum(1 for tp in tp_levels if tp["hit"])
        return {
            "total_levels": len(tp_levels),
            "hits": hits,
            "total_closed_pct": total_closed,
            "remaining_pct": 1.0 - total_closed,
            "all_hit": all(tp["hit"] for tp in tp_levels)
        }
