"""Feedback loop package: learning, confidence, RL, postmortem, pattern DB."""

from src.feedback.consecutive_loss_guard import ConsecutiveLossGuard
from src.feedback.confidence_scorer import ConfidenceScorer
from src.feedback.decision_log import DecisionLog
from src.feedback.outcome_log import OutcomeLog
from src.feedback.pattern_db import PatternDB
from src.feedback.postmortem_system import PostmortemSystem
from src.feedback.rl_updater import RLUpdater

__all__ = [
    "FeedbackLoop",
    "ConsecutiveLossGuard",
    "ConfidenceScorer",
    "DecisionLog",
    "OutcomeLog",
    "PatternDB",
    "PostmortemSystem",
    "RLUpdater",
]


class FeedbackLoop:
    """Centralised feedback orchestrator.

    Call ``on_trade_closed()`` after every closed trade to run the
    full learning pipeline:
    1. Log outcome
    2. Update RL confidence
    3. Check consecutive-loss guard
    4. Update PatternDB
    5. Run postmortem (on losses)
    """

    def __init__(
        self,
        decision_log: DecisionLog | None = None,
        outcome_log: OutcomeLog | None = None,
        confidence_scorer: ConfidenceScorer | None = None,
        rl_updater: RLUpdater | None = None,
        loss_guard: ConsecutiveLossGuard | None = None,
        pattern_db: PatternDB | None = None,
        postmortem: PostmortemSystem | None = None,
    ) -> None:
        self.decision_log = decision_log or DecisionLog()
        self.outcome_log = outcome_log or OutcomeLog()
        self.confidence = confidence_scorer or ConfidenceScorer()
        self.rl = rl_updater or RLUpdater(self.confidence)
        self.loss_guard = loss_guard or ConsecutiveLossGuard()
        self.pattern_db = pattern_db or PatternDB()
        self.postmortem = postmortem or PostmortemSystem()

    def on_trade_closed(
        self,
        trade_record: dict,
        entry_indicators: dict | None = None,
    ) -> dict:
        """Process a closed trade through the entire feedback pipeline.

        Returns a summary dict of all actions taken.
        """
        strategy_id = trade_record.get("strategy_id", "unknown")
        result = trade_record.get("result", "neutral")
        pnl = trade_record.get("pnl", 0.0)
        patterns = trade_record.get("entry", {}).get("patterns", [])
        if not patterns and entry_indicators:
            patterns = entry_indicators.get("indicators", {}).get("patterns_detected", [])

        # 1. Log outcome
        self.outcome_log.append(trade_record)

        # 2. RL update
        new_conf = self.rl.update(strategy_id, result, pnl)

        # 3. Consecutive loss guard
        guard_status = self.loss_guard.record(strategy_id, result)

        # 4. Pattern DB
        self.pattern_db.record_trade(patterns, result, pnl)

        # 5. Postmortem (only on loss)
        postmortem_result = None
        if result == "loss" and entry_indicators:
            postmortem_result = self.postmortem.analyse(trade_record, entry_indicators)

        return {
            "strategy_id": strategy_id,
            "result": result,
            "new_confidence": new_conf,
            "guard_status": guard_status,
            "postmortem": postmortem_result,
        }
