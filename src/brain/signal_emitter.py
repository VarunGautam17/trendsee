"""Final signal emitter that packages a raw signal into the canonical trade signal format."""

from __future__ import annotations

from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.brain.emitter")


class SignalEmitter:
    """Wrap a raw signal into the canonical trade signal JSON."""

    def emit(
        self,
        raw_signal: dict[str, Any],
        timestamp: str,
        sequence_id: int,
    ) -> dict[str, Any] | None:
        """Produce a trade signal or None for HOLD.

        Returns a dict ready for the Execution Engine.
        """
        action = raw_signal.get("action", "HOLD")
        if action not in ("BUY", "SELL"):
            logger.debug("SignalEmitter: action=%s -> no trade emitted.", action)
            return None

        signal = {
            "timestamp": timestamp,
            "sequence_id": sequence_id,
            "action": action,
            "symbol": "SIMULATED_TICKER",
            "strategy_id": raw_signal.get("strategy_id", "unknown"),
            "confidence": raw_signal.get("confidence", 0.0),
            "ai_prediction": raw_signal.get("ai_prediction"),
            "recent_context": raw_signal.get("recent_context", ""),
            "reason": raw_signal.get("reason", ""),
        }

        logger.info(
            "Emitted %s signal (strategy=%s confidence=%.2f)",
            action, signal["strategy_id"], signal["confidence"],
        )
        return signal
