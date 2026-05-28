"""Rolling circular buffer for recent chart images and metadata.

Keeps the last N captures in memory with an optional disk spillover
for replay / backtesting.
"""

from __future__ import annotations

import threading
from collections import deque
from pathlib import Path
from typing import Any, Deque

from src.utils.logger import get_logger

logger = get_logger("trendsee.buffer")

_DEFAULT_MAX_SIZE = 1440  # 24 h @ 1-min ticks


class BufferItem:
    """Single buffered capture with all associated data."""

    def __init__(
        self,
        sequence_id: int,
        image_path: Path,
        metadata: dict[str, Any],
        timestamp: str,
    ) -> None:
        self.sequence_id = sequence_id
        self.image_path = image_path
        self.metadata = metadata
        self.timestamp = timestamp


class BufferManager:
    """Thread-safe rolling buffer of chart captures."""

    def __init__(self, max_size: int = _DEFAULT_MAX_SIZE) -> None:
        self.max_size = max_size
        self._buffer: Deque[BufferItem] = deque(maxlen=max_size)
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def push(self, item: BufferItem) -> None:
        with self._lock:
            self._buffer.append(item)
        logger.debug("Buffer pushed seq=%d (size=%d)", item.sequence_id, len(self._buffer))

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    def get(self, sequence_id: int) -> BufferItem | None:
        with self._lock:
            for item in self._buffer:
                if item.sequence_id == sequence_id:
                    return item
        return None

    def latest(self, count: int = 1) -> list[BufferItem]:
        with self._lock:
            return list(self._buffer)[-count:]

    def all_items(self) -> list[BufferItem]:
        with self._lock:
            return list(self._buffer)

    def __len__(self) -> int:
        with self._lock:
            return len(self._buffer)

    # ------------------------------------------------------------------
    # Replay helpers
    # ------------------------------------------------------------------

    def replay_slice(self, start_seq: int, end_seq: int) -> list[BufferItem]:
        """Return items whose sequence_id falls in [start_seq, end_seq]."""
        with self._lock:
            return [it for it in self._buffer if start_seq <= it.sequence_id <= end_seq]

    def clear(self) -> None:
        with self._lock:
            self._buffer.clear()
        logger.info("Buffer cleared.")
