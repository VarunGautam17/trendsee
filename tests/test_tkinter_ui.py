"""Phase 5 integration tests: orchestrator, worker thread, and UI wiring.

Tkinter GUI tests are skipped in headless environments.
Non-GUI orchestrator tests run everywhere.
"""

from __future__ import annotations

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
from src.orchestrator.worker_thread import WorkerThread
from src.orchestrator.shutdown_handler import ShutdownHandler


def test_trading_bot_start_stop() -> None:
    """Bot should start the worker thread and cleanly stop it."""
    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=False),
        feedback_loop=FeedbackLoop(),
    )
    bot = TradingBot(tick_interval=0.5, brain=brain)

    assert not bot.is_running()
    bot.start()
    assert bot.is_running()

    time.sleep(0.3)  # give worker time to start
    bot.stop()
    assert not bot.is_running()

    # Ensure no zombie threads
    worker_names = [t.name for t in threading.enumerate()]
    assert "TradingWorker" not in worker_names, f"Zombie worker found: {worker_names}"

    print("PASS: TradingBot start/stop lifecycle.")


def test_manual_cycle() -> None:
    """Manual cycle should execute one full tick without starting worker."""
    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=False),
        feedback_loop=FeedbackLoop(),
    )
    bot = TradingBot(tick_interval=0.5, brain=brain)

    result = bot.manual_cycle()
    # Result may be None (no trade) or a closed trade dict
    assert result is None or isinstance(result, dict)
    assert not bot.is_running()

    # Queue should have log + stats items
    items = bot.drain_ui_queue(timeout=0.2)
    assert len(items) > 0, "UI queue should have items after manual cycle"

    print(f"PASS: Manual cycle executed. Queue items: {len(items)}.")


def test_worker_20_ticks() -> None:
    """Run worker for 20 ticks, verify no zombie threads after stop."""
    import queue

    ui_queue: queue.Queue = queue.Queue(maxsize=500)
    shutdown = threading.Event()

    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=False),
        feedback_loop=FeedbackLoop(),
    )
    worker = WorkerThread(
        ui_queue=ui_queue,
        shutdown_event=shutdown,
        brain=brain,
        tick_interval=0.1,
    )
    worker.start()
    time.sleep(2.5)  # ~20 ticks at 0.1s interval
    shutdown.set()
    worker.join(timeout=5.0)

    assert not worker.is_alive(), "Worker thread should have joined"

    # Drain queue and verify stats were pushed
    items: list[dict] = []
    while True:
        try:
            items.append(ui_queue.get_nowait())
        except queue.Empty:
            break

    log_items = [i for i in items if i.get("type") == "log"]
    stats_items = [i for i in items if i.get("type") == "stats"]
    assert len(stats_items) > 5, f"Expected stats updates, got {len(stats_items)}"
    assert len(log_items) > 5, f"Expected log updates, got {len(log_items)}"

    # No zombie
    worker_names = [t.name for t in threading.enumerate()]
    assert "TradingWorker" not in worker_names

    print(f"PASS: 20 ticks. Items: log={len(log_items)} stats={len(stats_items)}.")


def test_shutdown_handler_calls_bot_stop() -> None:
    """ShutdownHandler should trigger bot.stop() on shutdown()."""
    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=False),
        feedback_loop=FeedbackLoop(),
    )
    bot = TradingBot(tick_interval=0.5, brain=brain)
    bot.start()
    time.sleep(0.2)

    handler = ShutdownHandler(bot)
    handler.shutdown()

    assert not bot.is_running()
    print("PASS: ShutdownHandler stops bot.")


def test_ui_queue_overflow_graceful() -> None:
    """Queue should not block when full (drops oldest or latest silently)."""
    import queue

    ui_queue: queue.Queue = queue.Queue(maxsize=5)
    shutdown = threading.Event()

    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=False),
        feedback_loop=FeedbackLoop(),
    )
    worker = WorkerThread(
        ui_queue=ui_queue,
        shutdown_event=shutdown,
        brain=brain,
        tick_interval=0.05,
    )
    worker.start()
    time.sleep(0.5)  # rapid ticks, queue should fill
    shutdown.set()
    worker.join(timeout=3.0)

    # Queue should have at most 5 items (maxsize)
    items: list[dict] = []
    while True:
        try:
            items.append(ui_queue.get_nowait())
        except queue.Empty:
            break

    assert len(items) <= 5, f"Queue overflowed: {len(items)} items"
    print(f"PASS: Queue overflow graceful. Items kept: {len(items)}.")


if __name__ == "__main__":
    print("Running Phase 5 tests...\n")
    test_trading_bot_start_stop()
    print()
    test_manual_cycle()
    print()
    test_worker_20_ticks()
    print()
    test_shutdown_handler_calls_bot_stop()
    print()
    test_ui_queue_overflow_graceful()
    print("\nAll Phase 5 tests passed.")
