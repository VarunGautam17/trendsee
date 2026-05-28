"""Seed 200 synthetic trade records for dashboard testing.

Usage::

    python scripts/seed_trades.py
"""

from __future__ import annotations

import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.feedback.outcome_log import OutcomeLog
from src.feedback.pattern_db import PatternDB
from src.feedback.confidence_scorer import ConfidenceScorer

PATTERNS = [
    "bull_flag", "bear_flag", "ema_cross_up", "ema_cross_down",
    "double_top", "double_bottom", "resistance_break", "support_break",
    "vwap_bounce", "vwap_reject",
]
STRATEGIES = ["ema_cross", "vwap_bounce", "pattern_breakout"]


def main(n: int = 200) -> None:
    random.seed(42)
    outcome_log = OutcomeLog()
    pattern_db = PatternDB()
    confidence = ConfidenceScorer()

    now = datetime.now(timezone.utc)

    for i in range(n):
        sid = random.choice(STRATEGIES)
        result = random.choices(
            ["win", "loss", "win"],  # slight edge to wins
            weights=[0.45, 0.35, 0.20]
        )[0]
        pnl = random.uniform(50, 300) if result == "win" else random.uniform(-300, -50)
        patterns = random.sample(PATTERNS, k=random.randint(1, 3))
        ts = (now - timedelta(days=random.randint(0, 30), hours=random.randint(0, 23))).isoformat()

        trade_id = f"seed-{i:04d}"
        record = {
            "trade_id": trade_id,
            "strategy_id": sid,
            "result": result,
            "pnl": round(pnl, 2),
            "entry": {
                "price": round(random.uniform(80.0, 200.0), 2),
                "timestamp": ts,
                "patterns": patterns,
                "confidence": round(random.uniform(0.3, 1.0), 2),
            },
            "exit": {
                "price": round(random.uniform(80.0, 200.0), 2),
                "timestamp": ts,
            },
        }
        outcome_log.append(record)
        pattern_db.record_trade(patterns, result, pnl)

        # Also seed confidence scores
        old = confidence.get(sid)["confidence"]
        reward = 1.0 if result == "win" else -1.0
        alpha = 0.1
        new_conf = old + alpha * (reward - old)
        new_conf = max(0.0, min(1.0, new_conf))
        confidence.update(sid, new_conf)

    print(f"Seeded {n} synthetic trades.")
    print(f"  Outcome log: {outcome_log.file_path}")
    print(f"  Pattern DB: {pattern_db.file_path}")
    print(f"  Confidence: {confidence.file_path}")


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    main(count)
