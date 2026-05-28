"""Risk management layer.

Enforces position limits, daily trade caps, and max drawdown guards.
"""

from __future__ import annotations

from typing import Any

from src.brain.context_store import ContextStore
from src.utils.logger import get_logger

logger = get_logger("trendsee.brain.risk")


class RiskManager:
    """Filter raw signals through risk rules."""

    def __init__(
        self,
        context_store: ContextStore,
        max_open_positions: int = 1,
        daily_trade_cap: int = 10,
        max_drawdown_percent: float = 15.0,
    ) -> None:
        self.context = context_store
        self.max_open = max_open_positions
        self.daily_cap = daily_trade_cap
        self.max_dd = max_drawdown_percent

    def check(self, raw_signal: dict[str, Any]) -> dict[str, Any]:
        """Return the signal if it passes all risk checks, otherwise HOLD."""
        snap = self.context.snapshot()

        # 1. Max drawdown guard
        if snap.max_drawdown >= self.max_dd:
            logger.warning("Max drawdown %.2f%% exceeded; blocking all new trades.", snap.max_drawdown)
            return self._block(raw_signal, "Max drawdown exceeded")

        # 2. Open position limit
        if len(snap.open_positions) >= self.max_open:
            return self._block(raw_signal, "Max open positions reached")

        # 3. Daily trade cap
        if snap.daily_trades >= self.daily_cap:
            return self._block(raw_signal, "Daily trade cap reached")

        # 4. Zero / negative equity
        if snap.equity <= 0:
            return self._block(raw_signal, "Insolvent")

        logger.debug("Risk check passed for %s signal.", raw_signal.get("action"))
        return raw_signal

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _block(signal: dict[str, Any], reason: str) -> dict[str, Any]:
        return {
            "action": "HOLD",
            "confidence": 0.0,
            "reason": reason,
            "strategy_id": signal.get("strategy_id"),
            "ai_prediction": signal.get("ai_prediction"),
            "recent_context": signal.get("recent_context"),
        }
