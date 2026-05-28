"""Per-strategy confidence score tracker.

Maintains a rolling confidence per strategy in
``data/patterns/confidence.json``.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from src.utils.json_persistence import read_json, write_json
from src.utils.logger import get_logger

logger = get_logger("trendsee.feedback.confidence")

_DEFAULT_PATH = Path("data/patterns/confidence.json")


class ConfidenceScorer:
    """Track and update per-strategy confidence scores."""

    def __init__(self, file_path: str | Path | None = None) -> None:
        self.file_path = Path(file_path) if file_path else _DEFAULT_PATH
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._scores: dict[str, dict[str, Any]] = {}
        self._load()

    def get(self, strategy_id: str) -> dict[str, Any]:
        """Return current score dict for a strategy."""
        with self._lock:
            return dict(self._scores.get(strategy_id, self._default(strategy_id)))

    def update(self, strategy_id: str, new_confidence: float) -> None:
        """Persist a new confidence value for *strategy_id*."""
        new_confidence = max(0.0, min(1.0, new_confidence))
        with self._lock:
            entry = self._scores.setdefault(strategy_id, self._default(strategy_id))
            entry["confidence"] = round(new_confidence, 4)
            entry["updates"] = entry.get("updates", 0) + 1
            self._save()

        logger.debug("Confidence for '%s' updated to %.4f", strategy_id, new_confidence)

    def all_scores(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {k: dict(v) for k, v in self._scores.items()}

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        data = read_json(self.file_path, default={})
        if isinstance(data, dict):
            self._scores = data
        else:
            self._scores = {}

    def _save(self) -> None:
        write_json(self.file_path, self._scores)

    @staticmethod
    def _default(strategy_id: str) -> dict[str, Any]:
        return {
            "strategy_id": strategy_id,
            "confidence": 0.5,
            "updates": 0,
        }
