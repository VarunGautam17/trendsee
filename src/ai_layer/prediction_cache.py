"""LRU cache for AI predictions with 60-second TTL.

Keyed by a hash of the indicator subset so stable indicators reuse
the same prediction without burning API quota.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.ai.cache")

_DEFAULT_TTL = 60.0
_DEFAULT_CAPACITY = 128


class PredictionCache:
    """Thread-safe LRU cache with TTL eviction."""

    def __init__(self, capacity: int = _DEFAULT_CAPACITY, ttl: float = _DEFAULT_TTL) -> None:
        self.capacity = capacity
        self.ttl = ttl
        self._store: OrderedDict[str, tuple[dict[str, Any], float]] = OrderedDict()
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get(self, snapshot: dict[str, Any]) -> dict[str, Any] | None:
        """Return cached prediction if present and not expired."""
        key = self._hash(snapshot)
        with self._lock:
            if key not in self._store:
                return None
            value, expiry = self._store[key]
            if time.time() > expiry:
                del self._store[key]
                logger.debug("Cache entry expired for key %s...", key[:8])
                return None
            # Move to end (most recently used)
            self._store.move_to_end(key)
            logger.debug("Cache hit for key %s...", key[:8])
            return dict(value)

    def set(self, snapshot: dict[str, Any], prediction: dict[str, Any]) -> None:
        key = self._hash(snapshot)
        with self._lock:
            # Evict expired entries while we're at it
            now = time.time()
            expired = [k for k, (_, exp) in self._store.items() if now > exp]
            for k in expired:
                del self._store[k]

            # Evict oldest if at capacity
            if len(self._store) >= self.capacity:
                self._store.popitem(last=False)

            self._store[key] = (dict(prediction), now + self.ttl)
            self._store.move_to_end(key)
            logger.debug("Cached prediction for key %s...", key[:8])

    def clear(self) -> None:
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _hash(snapshot: dict[str, Any]) -> str:
        """Stable hash of the indicator subset that matters for predictions."""
        ind = snapshot.get("indicators", {})
        subset = {
            "price": ind.get("price"),
            "ema_9": ind.get("ema_9"),
            "ema_21": ind.get("ema_21"),
            "ema_50": ind.get("ema_50"),
            "rsi_14": ind.get("rsi_14"),
            "vwap": ind.get("vwap"),
            "patterns": sorted(ind.get("patterns_detected", [])),
        }
        raw = json.dumps(subset, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()
