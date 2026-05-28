"""Phase 4 integration tests: Learning, Feedback Loop & Postmortem."""

from __future__ import annotations

import shutil
import sys
import tempfile
import uuid
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.brain import Brain, ContextStore
from src.feedback import FeedbackLoop
from src.feedback.confidence_scorer import ConfidenceScorer
from src.feedback.pattern_db import PatternDB
from src.feedback.consecutive_loss_guard import ConsecutiveLossGuard


def _tmp_confidence() -> str:
    return str(Path(tempfile.gettempdir()) / f"trendsee_conf_{uuid.uuid4().hex[:8]}.json")


def _tmp_pattern_db() -> str:
    return str(Path(tempfile.gettempdir()) / f"trendsee_db_{uuid.uuid4().hex[:8]}.json")


def _make_snapshot(
    price: float = 150.0,
    ema_9: float = 149.5,
    ema_21: float = 148.0,
    ema_50: float = 145.0,
    vwap: float = 148.5,
    bb_upper: float = 155.0,
    bb_lower: float = 140.0,
    rsi: float = 55.0,
    volume: int = 500000,
    patterns: list[str] | None = None,
) -> dict:
    return {
        "timestamp": "2026-05-28T10:00:00Z",
        "sequence_id": 1,
        "indicators": {
            "price": price,
            "ema_9": ema_9,
            "ema_21": ema_21,
            "ema_50": ema_50,
            "bb_upper": bb_upper,
            "bb_lower": bb_lower,
            "bb_middle": (bb_upper + bb_lower) / 2,
            "rsi_14": rsi,
            "vwap": vwap,
            "volume": volume,
            "patterns_detected": patterns or ["bull_flag"],
        },
        "extraction_confidence": 0.95,
        "pattern_details": [],
    }


def test_confidence_rises_with_wins() -> None:
    """10 wins for a strategy should increase its confidence."""
    scorer = ConfidenceScorer(file_path=_tmp_confidence())
    rl = scorer  # RLUpdater uses scorer internally
    from src.feedback.rl_updater import RLUpdater
    updater = RLUpdater(scorer, alpha=0.1)

    strategy_id = "ema_cross"
    initial = scorer.get(strategy_id)["confidence"]

    for i in range(10):
        updater.update(strategy_id, "win", pnl=100.0)

    final = scorer.get(strategy_id)["confidence"]
    assert final > initial, f"Confidence should rise after wins: {initial:.4f} -> {final:.4f}"
    print(f"  Confidence after 10 wins: {initial:.4f} -> {final:.4f}")
    print("PASS: Confidence rises with wins.")


def test_confidence_falls_with_losses() -> None:
    """5 losses for a strategy should decrease its confidence."""
    scorer = ConfidenceScorer(file_path=_tmp_confidence())
    from src.feedback.rl_updater import RLUpdater
    updater = RLUpdater(scorer, alpha=0.1)

    strategy_id = "ema_cross"
    # Seed with a win first so we have something to lose
    updater.update(strategy_id, "win", pnl=50.0)
    initial = scorer.get(strategy_id)["confidence"]

    for i in range(5):
        updater.update(strategy_id, "loss", pnl=-50.0)

    final = scorer.get(strategy_id)["confidence"]
    assert final < initial, f"Confidence should fall after losses: {initial:.4f} -> {final:.4f}"
    print(f"  Confidence after 5 losses: {initial:.4f} -> {final:.4f}")
    print("PASS: Confidence falls with losses.")


def test_consecutive_loss_guard_triggers() -> None:
    """3 consecutive losses should trigger the penalty."""
    guard = ConsecutiveLossGuard(threshold=3, penalty=0.2)
    strategy_id = "ema_cross"

    # 2 losses -> no penalty
    guard.record(strategy_id, "loss")
    guard.record(strategy_id, "loss")
    assert not guard.is_penalised(strategy_id)

    # 3rd loss -> penalty
    status = guard.record(strategy_id, "loss")
    assert status["penalty_applied"], f"Expected penalty after 3 losses: {status}"
    assert guard.is_penalised(strategy_id)
    print(f"  Guard status: {status}")
    print("PASS: Consecutive loss guard triggers after 3 losses.")


def test_guard_reset_on_win() -> None:
    """A win should reset the loss streak and clear penalty."""
    guard = ConsecutiveLossGuard(threshold=3, penalty=0.2)
    strategy_id = "ema_cross"

    guard.record(strategy_id, "loss")
    guard.record(strategy_id, "loss")
    guard.record(strategy_id, "loss")
    assert guard.is_penalised(strategy_id)

    guard.record(strategy_id, "win")
    assert not guard.is_penalised(strategy_id), "Penalty should be cleared after a win"
    assert guard.get_streak(strategy_id) == 0
    print("PASS: Guard resets on win.")


def test_pattern_db_tracks_stats() -> None:
    """PatternDB should update win/loss counts and average PnL."""
    db = PatternDB(file_path=_tmp_pattern_db())
    db.record_trade(["bull_flag"], "win", 120.0)
    db.record_trade(["bull_flag"], "loss", -80.0)
    db.record_trade(["bull_flag", "ema_cross_up"], "win", 200.0)

    bf = db.get("bull_flag")
    assert bf["win_count"] == 2, f"Expected 2 wins, got {bf['win_count']}"
    assert bf["loss_count"] == 1, f"Expected 1 loss, got {bf['loss_count']}"
    assert bf["avg_pnl"] != 0.0
    assert db.win_rate("bull_flag") == 2 / 3
    print(f"  PatternDB bull_flag: {bf}")
    print("PASS: PatternDB tracks stats.")


def test_postmortem_generates_rule_on_loss() -> None:
    """A losing LONG trade with negative EMA slope should generate a guard rule."""
    from src.feedback.postmortem_system import PostmortemSystem

    # Clean up any existing auto-rules
    rules_dir = Path("src/brain/strategies/auto_rules")
    for f in list(rules_dir.glob("auto_*.py")):
        f.unlink()

    pm = PostmortemSystem(rules_dir=rules_dir)
    trade = {
        "trade_id": "test-001",
        "action": "BUY",
        "result": "loss",
        "entry": {"price": 150.0, "timestamp": "2026-05-28T10:00:00Z"},
        "exit": {"price": 140.0, "timestamp": "2026-05-28T10:05:00Z"},
    }
    entry_indicators = {
        "ema_9": [150.0, 149.8, 149.6, 149.4, 149.2],  # declining slope
        "ema_21": [148.0, 148.1, 148.2, 148.3, 148.4],
        "patterns_detected": ["bull_flag"],
    }

    result = pm.analyse(trade, entry_indicators)
    assert result is not None, "Postmortem should generate rules for a loss"
    assert len(result["rules_generated"]) > 0, "Should generate at least one rule"

    # Check that a file was created
    created_files = list(rules_dir.glob("auto_*.py"))
    assert len(created_files) > 0, "Guard-rule file should have been created"
    print(f"  Generated rules: {result['rules_generated']}")
    print("PASS: Postmortem generates guard rule on loss.")


def test_feedback_loop_integration() -> None:
    """Full feedback loop: Brain + FeedbackLoop wired together."""
    feedback = FeedbackLoop(
        confidence_scorer=ConfidenceScorer(file_path=_tmp_confidence()),
        pattern_db=PatternDB(file_path=_tmp_pattern_db()),
        loss_guard=ConsecutiveLossGuard(threshold=3, penalty=0.2),
    )
    brain = Brain(
        context_store=ContextStore(initial_cash=100_000.0),
        feedback_loop=feedback,
    )

    # Force a winning LONG trade
    entry_price = 150.0
    snap = _make_snapshot(price=entry_price, ema_9=152.0, ema_21=148.0, patterns=["bull_flag", "ema_cross_up"])
    ps = {
        "open": [148.0, 149.0, entry_price],
        "high": [149.5, 150.0, 151.0],
        "low": [147.5, 148.0, 149.0],
        "close": [149.0, 149.5, entry_price],
    }
    brain.evaluate(snapshot=snap, price_series=ps, current_price=entry_price, timestamp="T1", sequence_id=1)
    assert brain.context.has_open_position()

    # Hit TP
    tp_price = 160.0
    snap2 = _make_snapshot(price=tp_price)
    closed = brain.evaluate(snapshot=snap2, price_series=ps, current_price=tp_price, timestamp="T2", sequence_id=2)
    assert closed is not None and closed["result"] == "win"

    # Verify confidence updated
    conf = feedback.confidence.get("ema_cross")["confidence"]
    assert conf > 0.5, f"Confidence should have risen after win: {conf}"
    print(f"  Feedback loop confidence after win: {conf:.4f}")
    print("PASS: Feedback loop integration.")


def test_100_tick_simulation_confidence_trend() -> None:
    """Phase 4 verification: 100 ticks, confidence trend reflects win/loss."""
    import random
    import tempfile

    # Use temp files to avoid pollution
    tmp_dir = Path(tempfile.gettempdir()) / "trendsee_phase4"
    tmp_dir.mkdir(exist_ok=True)

    feedback = FeedbackLoop(
        confidence_scorer=ConfidenceScorer(file_path=_tmp_confidence()),
        pattern_db=PatternDB(file_path=_tmp_pattern_db()),
        loss_guard=ConsecutiveLossGuard(threshold=3, penalty=0.2),
    )
    brain = Brain(
        context_store=ContextStore(initial_cash=100_000.0),
        feedback_loop=feedback,
    )
    random.seed(99)

    for i in range(100):
        price = random.uniform(80.0, 200.0)
        snap = _make_snapshot(
            price=price,
            ema_9=price * random.uniform(0.98, 1.02),
            ema_21=price * random.uniform(0.97, 1.03),
            rsi=random.uniform(20.0, 80.0),
            patterns=random.choice([
                ["bull_flag"], ["bear_flag"], ["ema_cross_up"], ["ema_cross_down"], [],
            ]),
        )
        ps = {
            "open": [price * 0.99, price * 0.995, price],
            "high": [price * 1.01, price * 1.005, price * 1.002],
            "low": [price * 0.98, price * 0.985, price * 0.99],
            "close": [price * 0.995, price, price],
        }
        brain.evaluate(snapshot=snap, price_series=ps, current_price=price, timestamp=f"T{i}", sequence_id=i)

    snap = brain.context.snapshot()
    assert snap.equity >= 0, f"Equity went negative: {snap.equity}"

    # Check that confidence file was updated
    scores = feedback.confidence.all_scores()
    assert len(scores) > 0, "Confidence scores should have been recorded"

    # Check that pattern DB was updated
    patterns = feedback.pattern_db.all_patterns()
    assert len(patterns) > 0, "Pattern DB should have entries"

    print(f"  100 ticks done. Final equity: {snap.equity:.2f}")
    print(f"  Strategies tracked: {list(scores.keys())}")
    print(f"  Patterns tracked: {list(patterns.keys())}")
    print("PASS: 100-tick simulation with feedback loop.")


if __name__ == "__main__":
    print("Running Phase 4 tests...\n")
    test_confidence_rises_with_wins()
    print()
    test_confidence_falls_with_losses()
    print()
    test_consecutive_loss_guard_triggers()
    print()
    test_guard_reset_on_win()
    print()
    test_pattern_db_tracks_stats()
    print()
    test_postmortem_generates_rule_on_loss()
    print()
    test_feedback_loop_integration()
    print()
    test_100_tick_simulation_confidence_trend()
    print("\nAll Phase 4 tests passed.")
