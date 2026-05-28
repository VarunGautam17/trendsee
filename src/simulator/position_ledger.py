"""Open-position ledger.

Records active simulated positions with full entry metadata.
"""

from __future__ import annotations

import uuid
from typing import Any

from src.brain.context_store import ContextStore, Position
from src.utils.logger import get_logger

logger = get_logger("trendsee.simulator.ledger")


class PositionLedger:
    """Manage the lifecycle of open simulated positions."""

    def __init__(self, context_store: ContextStore) -> None:
        self.context = context_store

    def open(
        self,
        signal: dict[str, Any],
        entry_price: float,
        timestamp: str,
    ) -> str | None:
        """Open a new position from an execution signal.

        Returns the trade_id.
        """
        action = signal.get("action")
        if action not in ("BUY", "SELL"):
            logger.debug("No trade to open: action=%s", action)
            return None

        if self.context.has_open_position():
            logger.warning("Cannot open position: one already open.")
            return None

        trade_id = str(uuid.uuid4())[:8]
        position = Position(
            trade_id=trade_id,
            action=action,
            entry_price=entry_price,
            position_size=signal.get("position_size", 0.0),
            stop_loss=signal.get("stop_loss", 0.0),
            take_profit=signal.get("take_profit", 0.0),
            strategy_id=signal.get("strategy_id", "unknown"),
            confidence=signal.get("confidence", 0.0),
            entry_timestamp=timestamp,
        )

        # Margin used is effectively the risk amount for this trade
        margin = signal.get("risk_amount", 0.0)
        self.context.open_position(position, margin)
        return trade_id

    def close(self, trade_id: str, exit_price: float, timestamp: str) -> dict[str, Any]:
        """Close a position and return the closed trade record."""
        return self.context.close_position(trade_id, exit_price, timestamp)
