"""EMA Cross Strategy.

Fires LONG when EMA 9 crosses above EMA 21 (and price > EMA 50).
Fires SHORT when EMA 9 crosses below EMA 21 (and price < EMA 50).
"""

from __future__ import annotations

from typing import Any

from src.brain.strategies.base import BaseStrategy


class EmaCrossStrategy(BaseStrategy):
    strategy_id = "ema_cross"
    description = "Trade on EMA 9/21 crossovers confirmed by EMA 50"

    def evaluate(
        self,
        snapshot: dict[str, Any],
        recent_context: list[dict[str, Any]],
    ) -> dict[str, Any]:
        ind = snapshot.get("indicators", {})
        ema_9 = ind.get("ema_9")
        ema_21 = ind.get("ema_21")
        ema_50 = ind.get("ema_50")
        price = ind.get("price")

        if ema_9 is None or ema_21 is None or ema_50 is None or price is None:
            return {"action": "HOLD", "confidence": 0.0, "reason": "Missing EMA data"}

        if ema_9 > ema_21 and price > ema_50:
            return {
                "action": "BUY",
                "confidence": 0.75,
                "reason": f"EMA9({ema_9:.2f}) > EMA21({ema_21:.2f}) and price > EMA50",
            }
        elif ema_9 < ema_21 and price < ema_50:
            return {
                "action": "SELL",
                "confidence": 0.75,
                "reason": f"EMA9({ema_9:.2f}) < EMA21({ema_21:.2f}) and price < EMA50",
            }

        return {"action": "HOLD", "confidence": 0.0, "reason": "No EMA cross condition met"}
