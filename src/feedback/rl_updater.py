"""Reinforcement-learning style confidence updater.

After every closed trade, applies::

    new_confidence = old_confidence + alpha * (reward − old_confidence)

Reward mapping:
    win  →  +1.0
    loss →  −1.0
    neutral → 0.0
"""

from __future__ import annotations

from typing import Any

from src.feedback.confidence_scorer import ConfidenceScorer
from src.utils.logger import get_logger

logger = get_logger("trendsee.feedback.rl")


class RLUpdater:
    """Update strategy confidence via exponential moving-average RL."""

    def __init__(
        self,
        confidence_scorer: ConfidenceScorer,
        alpha: float = 0.1,
    ) -> None:
        self.scorer = confidence_scorer
        self.alpha = alpha

    def update(self, strategy_id: str, result: str, pnl: float = 0.0) -> float:
        """Apply the RL update rule and return the new confidence."""
        reward = self._result_to_reward(result, pnl)
        old = self.scorer.get(strategy_id)["confidence"]
        new_confidence = old + self.alpha * (reward - old)
        new_confidence = max(0.0, min(1.0, new_confidence))
        self.scorer.update(strategy_id, new_confidence)
        logger.info(
            "RL update for '%s': result=%s reward=%.1f old=%.4f new=%.4f",
            strategy_id, result, reward, old, new_confidence,
        )
        return new_confidence

    @staticmethod
    def _result_to_reward(result: str, pnl: float) -> float:
        if result == "win":
            return 1.0
        if result == "loss":
            return -1.0
        return 0.0
