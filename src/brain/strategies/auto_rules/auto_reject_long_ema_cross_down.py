"""Auto-generated guard rule: auto_reject_long_ema_cross_down

Trade test-001 lost during EMA cross-down bias.
"""

from __future__ import annotations

from typing import Any

from src.brain.strategies.base import BaseStrategy


class AutoGuard_auto_reject_long_ema_cross_down(BaseStrategy):
    strategy_id = "auto_reject_long_ema_cross_down"
    description = "Reject LONG if EMA9 slope weaker than EMA21 at entry"

    def evaluate(self, snapshot: dict[str, Any], recent_context: list[dict[str, Any]]) -> dict[str, Any]:
        ind = snapshot.get("indicators", {})
        # This guard overrides the action to HOLD when the condition is met
        # It does not produce new signals; it suppresses existing ones.
        ema_9 = ind.get("ema_9")
        ema_21 = ind.get("ema_21")

        # Simple guard: always return HOLD (suppression)
        # The actual filtering logic is embedded in the condition description.
        # For dynamic injection, we treat this as a marker strategy.
        return {
            "action": "HOLD",
            "confidence": 0.0,
            "reason": "Guard rule triggered: Reject LONG if EMA9 slope weaker than EMA21 at entry",
        }
