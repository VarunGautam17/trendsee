"""Risk-reward ratio calculator and enforcer."""

from __future__ import annotations

from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.execution.rr")


class RiskRewardCalc:
    """Ensure every trade meets the minimum risk-reward threshold."""

    def __init__(self, min_rr: float = 1.5) -> None:
        self.min_rr = min_rr

    def check(self, signal: dict[str, Any]) -> dict[str, Any] | None:
        """Return signal with ``risk_reward`` populated, or None if rejected."""
        entry = signal.get("entry_price", 0.0)
        sl = signal.get("stop_loss", 0.0)
        tp = signal.get("take_profit", 0.0)

        if entry <= 0 or sl <= 0 or tp <= 0:
            logger.warning("Invalid prices for RR calc: entry=%s sl=%s tp=%s", entry, sl, tp)
            return None

        risk = abs(entry - sl)
        reward = abs(tp - entry)

        if risk == 0:
            logger.warning("Zero risk distance; rejecting signal.")
            return None

        rr = reward / risk
        result = dict(signal)
        result["risk_reward"] = round(rr, 2)

        if rr < self.min_rr:
            logger.info(
                "RR %.2f below minimum %.2f; rejecting %s signal.",
                rr, self.min_rr, signal.get("action"),
            )
            return None

        logger.debug("RR check passed: %.2f (min=%.2f)", rr, self.min_rr)
        return result
