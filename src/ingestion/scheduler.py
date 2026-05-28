"""Tick scheduler for the ingestion pipeline.

Phase 1: provides manual tick triggering.  In Phase 5 this will be wired
into a background timer / Tkinter event loop.
"""

from __future__ import annotations

import threading
import time
from typing import Callable

from src.utils.logger import get_logger

logger = get_logger("trendsee.scheduler")


class Scheduler:
    """Configurable scheduler that can run manually or on a timer."""

    def __init__(
        self,
        tick_callback: Callable[[], None],
        interval_seconds: float = 60.0,
    ) -> None:
        self.tick_callback = tick_callback
        self.interval = max(interval_seconds, 1.0)
        self._running = False
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def manual_tick(self) -> None:
        """Execute a single tick immediately on the calling thread."""
        logger.debug("Manual tick triggered.")
        try:
            self.tick_callback()
        except Exception as exc:
            logger.exception("Tick callback failed: %s", exc)

    def start_auto(self) -> None:
        """Start the background timer thread."""
        if self._running:
            logger.warning("Scheduler already running.")
            return
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("Scheduler auto-mode started (interval=%.1fs).", self.interval)

    def stop(self) -> None:
        """Request graceful shutdown of the background thread."""
        if not self._running:
            return
        self._running = False
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            if self._thread.is_alive():
                logger.warning("Scheduler thread did not terminate within 5s.")
        logger.info("Scheduler stopped.")

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _loop(self) -> None:
        while self._running and not self._stop_event.is_set():
            t0 = time.time()
            try:
                self.tick_callback()
            except Exception as exc:
                logger.exception("Auto-tick callback failed: %s", exc)
            elapsed = time.time() - t0
            sleep_for = max(0.0, self.interval - elapsed)
            if self._stop_event.wait(timeout=sleep_for):
                break
