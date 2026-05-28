"""Structured logger that writes to file and pushes to an in-memory ring buffer."""

from __future__ import annotations

import logging
import os
import queue
import sys
import threading
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Deque

# ---------------------------------------------------------------------------
# Ring buffer for live UI consumption
# ---------------------------------------------------------------------------

_MAX_RING_SIZE = 1000
_ring_buffer: Deque[str] = deque(maxlen=_MAX_RING_SIZE)
_ring_lock = threading.Lock()


def get_ring_logs() -> list[str]:
    """Return a snapshot of the current ring-buffer contents."""
    with _ring_lock:
        return list(_ring_buffer)


def _push_to_ring(record: logging.LogRecord) -> None:
    """Append a formatted log line to the ring buffer."""
    msg = _format_record(record)
    with _ring_lock:
        _ring_buffer.append(msg)


def _format_record(record: logging.LogRecord) -> str:
    ts = datetime.fromtimestamp(record.created, tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    return f"[{ts}] {record.levelname}: {record.getMessage()}"


# ---------------------------------------------------------------------------
# Custom handler that both writes to file and pushes to ring buffer
# ---------------------------------------------------------------------------

class _TrendseeHandler(logging.Handler):
    """Thread-safe handler: writes formatted lines to a file *and* the ring buffer."""

    def __init__(self, file_path: Path) -> None:
        super().__init__()
        self.file_path = file_path
        self._file_lock = threading.Lock()
        # Ensure directory exists
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = _format_record(record)
            # Push to ring buffer (already thread-safe via its own lock)
            _push_to_ring(record)
            # Write to file under a separate lock
            with self._file_lock:
                with open(self.file_path, "a", encoding="utf-8") as fh:
                    fh.write(msg + "\n")
                    fh.flush()
                    os.fsync(fh.fileno())
        except Exception:
            self.handleError(record)


# ---------------------------------------------------------------------------
# Public factory
# ---------------------------------------------------------------------------

def get_logger(name: str = "trendsee", log_dir: str | Path | None = None) -> logging.Logger:
    """Return a configured logger instance.

    Args:
        name: Logger namespace.
        log_dir: Directory where ``trendsee.log`` will be written.
                 Defaults to ``data/logs/`` relative to the project root.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        # Already configured in this process
        return logger

    logger.setLevel(logging.DEBUG)

    # Determine log directory
    if log_dir is None:
        # Walk up from src/utils/logger.py to find project root
        project_root = Path(__file__).resolve().parent.parent.parent
        log_dir = project_root / "data" / "logs"
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    # Console handler (INFO+)
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))

    # File + ring handler (DEBUG+)
    file_handler = _TrendseeHandler(log_dir / "trendsee.log")
    file_handler.setLevel(logging.DEBUG)

    logger.addHandler(console)
    logger.addHandler(file_handler)

    return logger
