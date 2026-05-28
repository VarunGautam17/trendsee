"""Stress tests for the Trendsee trading system.

Scenarios:
  1. 500 rapid ticks with API disabled (fallback mode).
  2. 500 rapid ticks with API enabled and 50%% simulated failure rate.
  3. Concurrent UI interactions (start/stop/manual) during active trading.
"""

from __future__ import annotations

import queue
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.brain import Brain, ContextStore
from src.ai_layer import AILayer
from src.feedback import FeedbackLoop
from src.orchestrator.trading_bot import TradingBot
from src.orchestrator.worker_thread import WorkerThread
from src.utils.logger import get_logger

logger = get_logger("trendsee.stress")

_RAPID_TICKS = 300
_RAPID_INTERVAL = 0.05


def _run_rapid_ticks(use_api: bool, fail_rate: float = 0.0) -> dict:
    """Run rapid ticks and return basic stats."""
    ui_queue: queue.Queue = queue.Queue(maxsize=500)
    shutdown = threading.Event()

    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=use_api),
        feedback_loop=FeedbackLoop(),
    )

    if fail_rate > 0:
        # Patch the AI layer to randomly fail
        original_predict = brain.ai_layer.predict

        def _flaky_predict(*args, **kwargs):
            if random.random() < fail_rate:
                raise ConnectionError("Simulated API failure")
            return original_predict(*args, **kwargs)

        brain.ai_layer.predict = _flaky_predict

    worker = WorkerThread(
        ui_queue=ui_queue,
        shutdown_event=shutdown,
        brain=brain,
        tick_interval=_RAPID_INTERVAL,
    )
    worker.start()

    # Wait until sequence reaches target or timeout
    deadline = time.time() + 300
    while worker._sequence < _RAPID_TICKS and time.time() < deadline:
        time.sleep(0.2)

    shutdown.set()
    worker.join(timeout=30.0)

    # Drain queue
    items: list[dict] = []
    while True:
        try:
            items.append(ui_queue.get_nowait())
        except queue.Empty:
            break

    errors = [i for i in items if i.get("level") == "ERROR"]
    stats = [i for i in items if i.get("type") == "stats"]

    return {
        "ticks": worker._sequence,
        "errors": len(errors),
        "stats_updates": len(stats),
        "zombie": worker.is_alive(),
    }


def test_rapid_offline() -> None:
    print(f"Scenario 1: {_RAPID_TICKS} rapid ticks (offline / fallback mode)")
    result = _run_rapid_ticks(use_api=False)
    assert result["ticks"] >= _RAPID_TICKS * 0.7, f"Only {result['ticks']} ticks executed"
    assert not result["zombie"], "Worker thread is a zombie"
    print(f"  Ticks: {result['ticks']}  Errors: {result['errors']}  Stats: {result['stats_updates']}")
    print("PASS")


def test_rapid_flaky_api() -> None:
    print(f"Scenario 2: {_RAPID_TICKS} rapid ticks (50% simulated API failure)")
    result = _run_rapid_ticks(use_api=True, fail_rate=0.5)
    assert result["ticks"] >= _RAPID_TICKS * 0.7
    assert not result["zombie"]
    # System should gracefully degrade; some errors expected but not all
    assert result["errors"] < _RAPID_TICKS, "Too many unhandled errors"
    print(f"  Ticks: {result['ticks']}  Errors: {result['errors']}  Stats: {result['stats_updates']}")
    print("PASS")


def test_concurrent_ui_actions() -> None:
    print("Scenario 3: Concurrent start/stop/manual interactions")
    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=False),
        feedback_loop=FeedbackLoop(),
    )
    bot = TradingBot(tick_interval=0.1, brain=brain)

    results: list[str] = []

    def toggler() -> None:
        for _ in range(10):
            bot.start()
            time.sleep(0.15)
            bot.stop()
            time.sleep(0.15)
        results.append("toggle_ok")

    def manualer() -> None:
        for _ in range(10):
            bot.manual_cycle()
            time.sleep(0.2)
        results.append("manual_ok")

    t1 = threading.Thread(target=toggler)
    t2 = threading.Thread(target=manualer)
    t1.start()
    t2.start()
    t1.join(timeout=10.0)
    t2.join(timeout=10.0)

    assert len(results) == 2, f"Expected both threads to finish, got: {results}"
    assert not bot.is_running(), "Bot should not be running after concurrent test"
    zombies = [t.name for t in threading.enumerate() if "TradingWorker" in t.name]
    assert not zombies, f"Zombie worker after concurrent test: {zombies}"
    print("PASS")


if __name__ == "__main__":
    import random

    print("Running stress tests...\n")
    test_rapid_offline()
    print()
    test_rapid_flaky_api()
    print()
    test_concurrent_ui_actions()
    print("\nAll stress tests passed.")
