"""Weighted-confidence signal aggregator.

Resolves conflicts when multiple strategies (and optionally the AI
prediction) fire simultaneously.
"""

from __future__ import annotations

from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.brain.aggregator")


class SignalAggregator:
    """Combine strategy signals and AI bias into a final raw signal."""

    def __init__(
        self,
        ai_weight: float = 0.30,
        strategy_weight: float = 0.70,
    ) -> None:
        self.ai_weight = ai_weight
        self.strategy_weight = strategy_weight

    def aggregate(
        self,
        strategy_signals: list[dict[str, Any]],
        ai_prediction: dict[str, Any] | None = None,
        recent_context: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Resolve multiple signals into one unified raw signal.

        Returns a dict with:
            - ``action``: "BUY", "SELL", or "HOLD"
            - ``confidence``: float 0-1
            - ``strategy_id``: consensus or highest-confidence strategy
            - ``reason``: combined rationale
            - ``ai_prediction``: optional AI input
            - ``recent_context``: string summary
        """
        if not strategy_signals and ai_prediction is None:
            return {"action": "HOLD", "confidence": 0.0, "reason": "No signals"}

        # Count votes
        buy_votes = [s for s in strategy_signals if s.get("action") == "BUY"]
        sell_votes = [s for s in strategy_signals if s.get("action") == "SELL"]

        ai_action = ai_prediction.get("prediction") if ai_prediction else None
        ai_conf = ai_prediction.get("confidence", 0.0) if ai_prediction else 0.0

        # AI bias
        ai_buy_boost = self.ai_weight * ai_conf if ai_action == "LONG" else 0.0
        ai_sell_boost = self.ai_weight * ai_conf if ai_action == "SHORT" else 0.0

        # Strategy consensus scores
        buy_score = sum(s.get("confidence", 0.0) for s in buy_votes) * self.strategy_weight + ai_buy_boost
        sell_score = sum(s.get("confidence", 0.0) for s in sell_votes) * self.strategy_weight + ai_sell_boost

        # Recent context summary
        context_str = self._summarize_context(recent_context)

        if buy_score > sell_score and buy_votes:
            best = max(buy_votes, key=lambda x: x.get("confidence", 0.0))
            return {
                "action": "BUY",
                "confidence": round(min(buy_score, 1.0), 4),
                "strategy_id": best.get("strategy_id", "consensus"),
                "reason": best.get("reason", "BUY consensus"),
                "ai_prediction": ai_action,
                "recent_context": context_str,
            }
        elif sell_score > buy_score and sell_votes:
            best = max(sell_votes, key=lambda x: x.get("confidence", 0.0))
            return {
                "action": "SELL",
                "confidence": round(min(sell_score, 1.0), 4),
                "strategy_id": best.get("strategy_id", "consensus"),
                "reason": best.get("reason", "SELL consensus"),
                "ai_prediction": ai_action,
                "recent_context": context_str,
            }

        return {
            "action": "HOLD",
            "confidence": 0.0,
            "reason": "No clear consensus",
            "ai_prediction": ai_action,
            "recent_context": context_str,
        }

    @staticmethod
    def _summarize_context(recent_context: list[dict[str, Any]] | None) -> str:
        if not recent_context:
            return "No recent trades"
        wins = sum(1 for t in recent_context if t.get("result") == "win")
        losses = sum(1 for t in recent_context if t.get("result") == "loss")
        return f"{wins} wins, {losses} losses in last {len(recent_context)} trades"
