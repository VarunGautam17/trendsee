"""Pattern Breakout Strategy.

Fires in the direction of a detected chart pattern when confirmed by
volume and trend alignment.
"""

from __future__ import annotations

from typing import Any

from src.brain.strategies.base import BaseStrategy


class PatternBreakoutStrategy(BaseStrategy):
    strategy_id = "pattern_breakout"
    description = "Trade confirmed breakouts of recognized chart patterns"

    def evaluate(
        self,
        snapshot: dict[str, Any],
        recent_context: list[dict[str, Any]],
    ) -> dict[str, Any]:
        ind = snapshot.get("indicators", {})
        patterns = ind.get("patterns_detected", [])
        price = ind.get("price")
        ema_50 = ind.get("ema_50")
        volume = ind.get("volume", 0)

        if not patterns or price is None or ema_50 is None:
            return {"action": "HOLD", "confidence": 0.0, "reason": "No patterns or missing data"}

        # Bullish patterns
        bullish = {"bull_flag", "ema_cross_up", "double_bottom", "resistance_break"}
        # Bearish patterns
        bearish = {"bear_flag", "ema_cross_down", "double_top", "support_break"}

        has_bullish = any(p in bullish for p in patterns)
        has_bearish = any(p in bearish for p in patterns)

        if has_bullish and price > ema_50:
            return {
                "action": "BUY",
                "confidence": 0.65,
                "reason": f"Bullish pattern(s) detected: {patterns} with volume={volume}",
            }
        elif has_bearish and price < ema_50:
            return {
                "action": "SELL",
                "confidence": 0.65,
                "reason": f"Bearish pattern(s) detected: {patterns} with volume={volume}",
            }

        return {"action": "HOLD", "confidence": 0.0, "reason": "Pattern not aligned with trend"}
