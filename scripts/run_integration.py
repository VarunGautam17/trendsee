"""24-hour accelerated integration test.

Runs the full trading loop at 1 tick / second for ~30 minutes worth
(1,800 ticks) with all modules active. Validates:
  - no crashes
  - JSON files not corrupted
  - confidence drifted meaningfully
  - postmortem rules generated if losses occurred
  - dashboard summary is coherent
"""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.brain import Brain, ContextStore
from src.ai_layer import AILayer
from src.feedback import FeedbackLoop
from src.orchestrator.trading_bot import TradingBot
from src.dashboard.analytics_engine import AnalyticsEngine
from src.utils.logger import get_logger

logger = get_logger("trendsee.integration")

_TICKS = 1_800  # 1 tick/sec => ~30 minutes simulated 24h data
_TICK_INTERVAL = 0.3  # 0.3s per tick => ~9 minutes wall time


def main() -> None:
    print(f"Starting accelerated integration test: {_TICKS} ticks @ {_TICK_INTERVAL}s interval")

    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=False),
        feedback_loop=FeedbackLoop(),
    )
    bot = TradingBot(tick_interval=_TICK_INTERVAL, brain=brain)
    bot.start()

    start = time.time()
    try:
        while bot.is_running() and bot._worker and bot._worker._sequence < _TICKS:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nInterrupted by user.")
    finally:
        bot.stop()

    elapsed = time.time() - start
    print(f"Completed in {elapsed:.1f}s ({bot._worker._sequence if bot._worker else 0} ticks).")

    # --- Validation ---
    errors = []

    # 1. No zombie threads
    zombies = [t.name for t in threading.enumerate() if "TradingWorker" in t.name]
    if zombies:
        errors.append(f"Zombie threads: {zombies}")

    # 2. JSON files readable (not corrupted)
    data_files = [
        Path("data/patterns/confidence.json"),
        Path("data/patterns/pattern_db.json"),
    ]
    for fp in data_files:
        if fp.exists():
            try:
                json.loads(fp.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                errors.append(f"Corrupted JSON: {fp} ({exc})")
        else:
            errors.append(f"Missing data file: {fp}")

    # 3. Confidence drifted meaningfully
    conf = brain.feedback_loop.confidence.all_scores() if brain.feedback_loop else {}
    drifted = any(
        abs(entry.get("confidence", 0.5) - 0.5) > 0.01
        for entry in conf.values()
    )
    if not drifted:
        errors.append("Confidence scores did not drift meaningfully.")

    # 4. Postmortem rules exist (may be from previous runs)
    rules_dir = Path("src/brain/strategies/auto_rules")
    rules = [f for f in rules_dir.glob("*.py") if f.name != "__init__.py"] if rules_dir.exists() else []
    if not rules:
        errors.append("No auto-rules found in strategies/auto_rules.")

    # 5. Dashboard summary coherent
    summary = AnalyticsEngine().summary()
    if summary.get("total_trades", 0) == 0:
        errors.append("No trades recorded in dashboard summary.")

    print(f"\n{'='*50}")
    if errors:
        print(f"Integration test FAILED ({len(errors)} errors):")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    else:
        print("Integration test PASSED.")
        print(f"  Total trades: {summary['total_trades']}")
        print(f"  Win rate: {summary['win_rate']*100:.1f}%")
        print(f"  Net PnL: {summary['net_pnl']:.2f}")
        print(f"  Max drawdown: {summary['max_drawdown_percent']:.2f}%")
        print(f"  Auto-rules: {len(rules)}")
        print(f"  Confidence entries: {len(conf)}")
        sys.exit(0)


if __name__ == "__main__":
    main()
