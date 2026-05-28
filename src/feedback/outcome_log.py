"""Outcome log: links trade IDs to closed outcomes.

Complements DecisionLog by storing the final result of every trade.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.feedback.outcome")

_DEFAULT_PATH = Path("data/trades/outcomes.jsonl")


class OutcomeLog:
    """Thread-safe append-only JSON lines store for trade outcomes."""

    def __init__(self, file_path: str | Path | None = None) -> None:
        self.file_path = Path(file_path) if file_path else _DEFAULT_PATH
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def append(self, record: dict[str, Any]) -> None:
        """Append an outcome record with auto timestamp."""
        record = dict(record)
        if "logged_at" not in record:
            record["logged_at"] = datetime.now(timezone.utc).isoformat()

        with self._lock:
            with open(self.file_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                fh.flush()

        logger.debug("OutcomeLog appended trade_id=%s result=%s", record.get("trade_id"), record.get("result"))

    def read_all(self) -> list[dict[str, Any]]:
        if not self.file_path.exists():
            return []
        with self._lock:
            records = []
            with open(self.file_path, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        try:
                            records.append(json.loads(line))
                        except json.JSONDecodeError:
                            continue
            return records

    def get_by_trade_id(self, trade_id: str) -> dict[str, Any] | None:
        """Return the most recent outcome for a given trade_id."""
        for record in reversed(self.read_all()):
            if record.get("trade_id") == trade_id:
                return record
        return None

    def last_n(self, n: int = 10) -> list[dict[str, Any]]:
        """Return the last *n* records efficiently."""
        all_records = self.read_all()
        return all_records[-n:]
