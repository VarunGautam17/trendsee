"""Orchestrator for Phase 5: Tkinter + worker thread integration.

Owns the worker thread, UISyncQueue, and exposes start/stop/manual_cycle.
On stop: sets event, joins worker, flushes JSON buffers.
"""

from __future__ import annotations

import queue
import sys
import threading
import time
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.orchestrator.worker_thread import WorkerThread
from src.utils.logger import get_logger

logger = get_logger("trendsee.orchestrator")

_DEFAULT_QUEUE_MAX = 500


CaptureAdapter = Any  # duck-type: needs generate_chart(sequence_id) -> (Path, dict)


class TradingBot:
    """Thread-safe controller that owns the worker thread."""

    def __init__(
        self,
        tick_interval: float = 10.0,
        brain=None,
        capture_adapter: CaptureAdapter | None = None,
    ) -> None:
        self.tick_interval = tick_interval
        self.brain = brain
        self.capture_adapter = capture_adapter

        self._running = False
        self._lock = threading.Lock()
        self._shutdown_event = threading.Event()
        self._ui_queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=_DEFAULT_QUEUE_MAX)
        self._worker: WorkerThread | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        with self._lock:
            if self._running:
                logger.warning("TradingBot.start() called while already running.")
                return
            self._running = True
            self._shutdown_event.clear()

        self._worker = WorkerThread(
            ui_queue=self._ui_queue,
            shutdown_event=self._shutdown_event,
            brain=self.brain,
            tick_interval=self.tick_interval,
            capture_adapter=self.capture_adapter,
        )
        self._worker.start()
        logger.info("TradingBot started.")

    def stop(self) -> None:
        """Request graceful shutdown and join the worker thread."""
        with self._lock:
            if not self._running:
                return
            self._running = False

        self._shutdown_event.set()
        logger.info("TradingBot stop requested; waiting for worker...")

        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=5.0)
            if self._worker.is_alive():
                logger.warning("Worker thread did not join within 5s.")

        logger.info("TradingBot stopped.")

    def manual_cycle(self) -> dict[str, Any] | None:
        """Execute a single tick synchronously without starting the worker."""
        if self._running:
            logger.warning("Cannot manual_cycle while worker is running.")
            return None

        worker = WorkerThread(
            ui_queue=self._ui_queue,
            shutdown_event=threading.Event(),
            brain=self.brain,
            tick_interval=0.0,
            capture_adapter=self.capture_adapter,
        )
        return worker.manual_tick()

    def is_running(self) -> bool:
        with self._lock:
            return self._running

    # ------------------------------------------------------------------
    # Queue access (for UI)
    # ------------------------------------------------------------------

    def get_ui_queue(self) -> queue.Queue[dict[str, Any]]:
        return self._ui_queue

    def drain_ui_queue(self, timeout: float = 0.05) -> list[dict[str, Any]]:
        """Drain available items without blocking."""
        items: list[dict[str, Any]] = []
        while True:
            try:
                item = self._ui_queue.get(timeout=timeout)
                items.append(item)
            except queue.Empty:
                break
        return items
