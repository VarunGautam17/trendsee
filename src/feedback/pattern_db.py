"""Pattern performance database.

JSON store of `{pattern_id, win_count, loss_count, avg_pnl, last_updated}`
updated after every closed trade.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.utils.json_persistence import read_json, write_json
from src.utils.logger import get_logger

logger = get_logger("trendsee.feedback.pattern_db")

_DEFAULT_PATH = Path("data/patterns/pattern_db.json")


class PatternDB:
    """Track win/loss statistics per detected pattern."""

    def __init__(self, file_path: str | Path | None = None) -> None:
        self.file_path = Path(file_path) if file_path else _DEFAULT_PATH
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._data: dict[str, dict[str, Any]] = {}
        self._load()

    def record_trade(
        self,
        patterns: list[str],
        result: str,
        pnl: float,
    ) -> None:
        """Update stats for every pattern present in the trade."""
        with self._lock:
            for pattern_id in patterns:
                entry = self._data.setdefault(pattern_id, self._default(pattern_id))
                if result == "win":
                    entry["win_count"] += 1
                elif result == "loss":
                    entry["loss_count"] += 1

                # Update running average PnL
                total = entry["win_count"] + entry["loss_count"]
                old_avg = entry["avg_pnl"]
                entry["avg_pnl"] = round(old_avg + (pnl - old_avg) / total, 4)
                entry["last_updated"] = datetime.now(timezone.utc).isoformat()

            self._save()

        logger.debug("PatternDB updated for patterns: %s", patterns)

    def get(self, pattern_id: str) -> dict[str, Any]:
        with self._lock:
            return dict(self._data.get(pattern_id, self._default(pattern_id)))

    def all_patterns(self) -> dict[str, dict[str, Any]]:
        with self._lock:
            return {k: dict(v) for k, v in self._data.items()}

    def win_rate(self, pattern_id: str) -> float:
        entry = self.get(pattern_id)
        total = entry["win_count"] + entry["loss_count"]
        if total == 0:
            return 0.0
        return entry["win_count"] / total

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _load(self) -> None:
        data = read_json(self.file_path, default={})
        if isinstance(data, dict):
            self._data = data
        else:
            self._data = {}

    def _save(self) -> None:
        write_json(self.file_path, self._data)

    @staticmethod
    def _default(pattern_id: str) -> dict[str, Any]:
        return {
            "pattern_id": pattern_id,
            "win_count": 0,
            "loss_count": 0,
            "avg_pnl": 0.0,
            "last_updated": None,
        }
