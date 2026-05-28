"""VWAP Bounce Strategy.

Fires LONG when price pulls back to VWAP in an uptrend (price > EMA 50).
Fires SHORT when price rallies to VWAP in a downtrend (price < EMA 50).
"""

from __future__ import annotations

from typing import Any

from src.brain.strategies.base import BaseStrategy


class VwapBounceStrategy(BaseStrategy):
    strategy_id = "vwap_bounce"
    description = "Trade bounces off the VWAP line in the direction of the primary trend"

    def evaluate(
        self,
        snapshot: dict[str, Any],
        recent_context: list[dict[str, Any]],
    ) -> dict[str, Any]:
        ind = snapshot.get("indicators", {})
        price = ind.get("price")
        vwap = ind.get("vwap")
        ema_50 = ind.get("ema_50")

        if price is None or vwap is None or ema_50 is None:
            return {"action": "HOLD", "confidence": 0.0, "reason": "Missing VWAP/price data"}

        # Proximity threshold: within 0.5 % of VWAP
        proximity = abs(price - vwap) / vwap if vwap else 1.0

        if proximity < 0.005 and price > ema_50:
            return {
                "action": "BUY",
                "confidence": 0.70,
                "reason": f"Price near VWAP ({price:.2f} vs {vwap:.2f}) in uptrend",
            }
        elif proximity < 0.005 and price < ema_50:
            return {
                "action": "SELL",
                "confidence": 0.70,
                "reason": f"Price near VWAP ({price:.2f} vs {vwap:.2f}) in downtrend",
            }

        return {"action": "HOLD", "confidence": 0.0, "reason": "Price not near VWAP"}
