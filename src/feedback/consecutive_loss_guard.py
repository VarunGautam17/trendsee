"""Consecutive-loss guard.

Tracks per-strategy loss streaks. After 3 consecutive losses,
reduce the strategy's max confidence by 0.2 and emit a warning.
"""

from __future__ import annotations

import threading
from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.feedback.loss_guard")


class ConsecutiveLossGuard:
    """Throttle strategies that hit losing streaks."""

    def __init__(self, threshold: int = 3, penalty: float = 0.2) -> None:
        self.threshold = threshold
        self.penalty = penalty
        self._streaks: dict[str, int] = {}
        self._penalised: dict[str, bool] = {}
        self._lock = threading.Lock()

    def record(self, strategy_id: str, result: str) -> dict[str, Any]:
        """Record the outcome and return a status dict.

        If the streak hits the threshold, the status will contain
        ``penalty_applied=True`` and the suggested max confidence.
        """
        with self._lock:
            if result == "loss":
                self._streaks[strategy_id] = self._streaks.get(strategy_id, 0) + 1
            elif result == "win":
                self._streaks[strategy_id] = 0
                self._penalised.pop(strategy_id, None)

            streak = self._streaks.get(strategy_id, 0)
            if streak >= self.threshold and not self._penalised.get(strategy_id):
                self._penalised[strategy_id] = True
                max_conf = max(0.0, 1.0 - self.penalty)
                logger.warning(
                    "Strategy '%s' hit %d consecutive losses. Reducing max confidence to %.2f.",
                    strategy_id, streak, max_conf,
                )
                return {
                    "penalty_applied": True,
                    "strategy_id": strategy_id,
                    "streak": streak,
                    "max_confidence": max_conf,
                }

            return {
                "penalty_applied": False,
                "strategy_id": strategy_id,
                "streak": streak,
            }

    def is_penalised(self, strategy_id: str) -> bool:
        with self._lock:
            return self._penalised.get(strategy_id, False)

    def reset(self, strategy_id: str) -> None:
        with self._lock:
            self._streaks.pop(strategy_id, None)
            self._penalised.pop(strategy_id, None)

    def get_streak(self, strategy_id: str) -> int:
        with self._lock:
            return self._streaks.get(strategy_id, 0)
