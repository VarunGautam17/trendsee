"""PnL calculator for closed trades.

Also provides utility methods for unrealized PnL.
"""

from __future__ import annotations

from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.simulator.pnl")


class PnLCalculator:
    """Compute absolute and percentage profit/loss."""

    @staticmethod
    def compute(
        entry_price: float,
        exit_price: float,
        position_size: float,
        action: str,
    ) -> dict[str, float]:
        """Compute PnL for a closed trade.

        Returns:
            ``{"pnl": float, "pnl_percent": float}``
        """
        if action == "BUY":
            pnl = (exit_price - entry_price) * position_size
        else:
            pnl = (entry_price - exit_price) * position_size

        if position_size == 0 or entry_price == 0:
            pnl_percent = 0.0
        else:
            pnl_percent = (pnl / (entry_price * position_size)) * 100.0

        return {
            "pnl": round(pnl, 2),
            "pnl_percent": round(pnl_percent, 4),
        }

    @staticmethod
    def unrealized(
        entry_price: float,
        current_price: float,
        position_size: float,
        action: str,
    ) -> float:
        """Return current unrealized PnL."""
        if action == "BUY":
            return (current_price - entry_price) * position_size
        return (entry_price - current_price) * position_size
