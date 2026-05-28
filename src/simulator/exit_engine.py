"""Exit engine.

Monitors subsequent price ticks and decides when to close an open
position (SL hit, TP hit, or pattern reversal).
"""

from __future__ import annotations

from typing import Any

from src.brain.context_store import ContextStore
from src.simulator.pnl_calculator import PnLCalculator
from src.utils.logger import get_logger

logger = get_logger("trendsee.simulator.exit")


class ExitEngine:
    """Evaluate whether an open position should be closed on each tick."""

    def __init__(self, context_store: ContextStore) -> None:
        self.context = context_store
        self.pnl_calc = PnLCalculator()

    def evaluate(
        self,
        current_price: float,
        timestamp: str,
        current_patterns: list[str] | None = None,
    ) -> dict[str, Any] | None:
        """Check if the open position should be closed.

        Returns a closed trade record if exited, otherwise None.
        """
        position = self.context.get_open_position()
        if position is None:
            return None

        exit_reason = None
        exit_price = current_price

        # 1. Stop-loss
        if position.action == "BUY" and current_price <= position.stop_loss:
            exit_reason = "stop_loss"
            exit_price = position.stop_loss
        elif position.action == "SELL" and current_price >= position.stop_loss:
            exit_reason = "stop_loss"
            exit_price = position.stop_loss

        # 2. Take-profit
        elif position.action == "BUY" and current_price >= position.take_profit:
            exit_reason = "take_profit"
            exit_price = position.take_profit
        elif position.action == "SELL" and current_price <= position.take_profit:
            exit_reason = "take_profit"
            exit_price = position.take_profit

        # 3. Pattern reversal (early exit)
        elif current_patterns and self._is_reversal(position.action, current_patterns):
            exit_reason = "pattern_reversal"
            exit_price = current_price

        if exit_reason:
            record = self.context.close_position(position.trade_id, exit_price, timestamp)
            record["exit_reason"] = exit_reason
            logger.info(
                "Position %s exited via %s at %.2f (pnl=%.2f)",
                position.trade_id, exit_reason, exit_price, record.get("pnl", 0.0),
            )
            return record

        # Update unrealized PnL for UI / tracking
        self.context.update_unrealized(current_price)
        return None

    @staticmethod
    def _is_reversal(position_action: str, patterns: list[str]) -> bool:
        """Detect a pattern that suggests the current move is reversing."""
        bullish = {"bull_flag", "ema_cross_up", "double_bottom", "resistance_break"}
        bearish = {"bear_flag", "ema_cross_down", "double_top", "support_break"}

        if position_action == "BUY":
            # If we see a bearish pattern while long, consider reversal
            return any(p in bearish for p in patterns)
        else:
            return any(p in bullish for p in patterns)
