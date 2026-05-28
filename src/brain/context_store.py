"""Portfolio state manager: cash, equity, open positions, unrealized PnL.

Thread-safe via internal locking so the trading loop and UI can both
read balances safely.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.brain.context")


@dataclass
class Position:

    trade_id: str
    action: str  # BUY (LONG) or SELL (SHORT)
    entry_price: float
    position_size: float
    stop_loss: float
    take_profit: float
    strategy_id: str
    confidence: float
    entry_timestamp: str
    unrealized_pnl: float = 0.0


@dataclass
class PortfolioSnapshot:
    """Read-only snapshot of portfolio state for strategies / UI."""

    cash: float
    equity: float
    open_positions: list[Position]
    unrealized_pnl: float
    realized_pnl: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    max_drawdown: float
    daily_trades: int


class ContextStore:
    """Centralised, thread-safe portfolio state."""

    def __init__(
        self,
        initial_cash: float = 100_000.0,
    ) -> None:
        self._cash = initial_cash
        self._initial_equity = initial_cash
        self._open_positions: list[Position] = []
        self._realized_pnl = 0.0
        self._total_trades = 0
        self._winning_trades = 0
        self._losing_trades = 0
        self._max_equity = initial_cash
        self._daily_trades = 0
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    def snapshot(self) -> PortfolioSnapshot:
        with self._lock:
            unrealized = sum(p.unrealized_pnl for p in self._open_positions)
            equity = self._cash + unrealized
            max_dd = self._calc_max_drawdown(equity)
            return PortfolioSnapshot(
                cash=round(self._cash, 2),
                equity=round(equity, 2),
                open_positions=list(self._open_positions),
                unrealized_pnl=round(unrealized, 2),
                realized_pnl=round(self._realized_pnl, 2),
                total_trades=self._total_trades,
                winning_trades=self._winning_trades,
                losing_trades=self._losing_trades,
                max_drawdown=round(max_dd, 2),
                daily_trades=self._daily_trades,
            )

    def has_open_position(self) -> bool:
        with self._lock:
            return len(self._open_positions) > 0

    def get_open_position(self) -> Position | None:
        with self._lock:
            return self._open_positions[0] if self._open_positions else None

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def open_position(self, position: Position, margin_used: float) -> None:
        with self._lock:
            if self._open_positions:
                logger.warning("Attempted to open position while one already open.")
                return
            self._open_positions.append(position)
            self._cash -= margin_used
            self._daily_trades += 1
            self._total_trades += 1
            logger.info(
                "Opened %s position: size=%.2f entry=%.2f strategy=%s",
                position.action, position.position_size, position.entry_price, position.strategy_id,
            )

    def close_position(self, trade_id: str, exit_price: float, exit_timestamp: str) -> dict[str, Any]:
        """Close a position and update realized PnL.

        Returns the closed trade record.
        """
        with self._lock:
            pos = next((p for p in self._open_positions if p.trade_id == trade_id), None)
            if pos is None:
                logger.warning("Close requested for unknown trade_id: %s", trade_id)
                return {}

            self._open_positions.remove(pos)

            # Compute PnL
            if pos.action == "BUY":
                pnl = (exit_price - pos.entry_price) * pos.position_size
            else:
                pnl = (pos.entry_price - exit_price) * pos.position_size

            self._cash += pnl
            self._realized_pnl += pnl

            if pnl > 0:
                self._winning_trades += 1
                result = "win"
            elif pnl < 0:
                self._losing_trades += 1
                result = "loss"
            else:
                result = "neutral"

            # Update max equity for drawdown calc
            current_equity = self._cash
            if current_equity > self._max_equity:
                self._max_equity = current_equity

            record = {
                "trade_id": trade_id,
                "action": pos.action,
                "entry": {
                    "timestamp": pos.entry_timestamp,
                    "price": pos.entry_price,
                    "confidence": pos.confidence,
                },
                "exit": {
                    "timestamp": exit_timestamp,
                    "price": exit_price,
                },
                "position_size": pos.position_size,
                "strategy_id": pos.strategy_id,
                "pnl": round(pnl, 2),
                "pnl_percent": round((pnl / pos.entry_price / pos.position_size) * 100, 4) if pos.position_size else 0.0,
                "result": result,
            }

            logger.info(
                "Closed %s position: entry=%.2f exit=%.2f pnl=%.2f result=%s",
                pos.action, pos.entry_price, exit_price, pnl, result,
            )
            return record

    def update_unrealized(self, current_price: float) -> None:
        """Recalculate unrealized PnL for all open positions."""
        with self._lock:
            for pos in self._open_positions:
                if pos.action == "BUY":
                    pos.unrealized_pnl = (current_price - pos.entry_price) * pos.position_size
                else:
                    pos.unrealized_pnl = (pos.entry_price - current_price) * pos.position_size

    def reset_daily_trades(self) -> None:
        with self._lock:
            self._daily_trades = 0

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _calc_max_drawdown(self, current_equity: float) -> float:
        if self._max_equity <= 0:
            return 0.0
        dd = (self._max_equity - current_equity) / self._max_equity * 100
        return max(dd, 0.0)
