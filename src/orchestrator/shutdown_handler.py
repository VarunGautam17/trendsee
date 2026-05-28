"""Graceful shutdown handler.

Catches SIGINT / SIGTERM / window-close and triggers a clean stop
that flushes JSON buffers and joins the worker thread.
"""

from __future__ import annotations

import signal
import sys
import threading
from typing import Callable

from src.utils.logger import get_logger

logger = get_logger("trendsee.shutdown")


class ShutdownHandler:
    """Wraps a TradingBot and ensures graceful shutdown on signals."""

    def __init__(
        self,
        bot,
        on_shutdown: Callable | None = None,
    ) -> None:
        """Args:
            bot: an object with a ``stop()`` method.
            on_shutdown: optional callback after bot.stop().
        """
        self.bot = bot
        self.on_shutdown = on_shutdown
        self._registered = False

    def register(self) -> None:
        """Bind OS signals to the graceful shutdown routine."""
        if self._registered:
            return

        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)
        if hasattr(signal, "SIGBREAK"):
            signal.signal(signal.SIGBREAK, self._handle_signal)

        self._registered = True
        logger.debug("Shutdown handlers registered.")

    def _handle_signal(self, signum: int, _frame: object) -> None:
        logger.info("Received signal %d; initiating graceful shutdown.", signum)
        self.shutdown()

    def shutdown(self) -> None:
        """Call bot.stop() and optional callback."""
        try:
            self.bot.stop()
        except Exception as exc:
            logger.exception("Error during shutdown: %s", exc)
        if self.on_shutdown:
            try:
                self.on_shutdown()
            except Exception as exc:
                logger.exception("Error in shutdown callback: %s", exc)
