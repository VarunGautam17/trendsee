"""Append-only decision log (JSON lines).

Stores every signal / trade decision so the feedback loop can replay
and learn from historical choices.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.feedback.decision")

_DEFAULT_PATH = Path("data/trades/decisions.jsonl")


class DecisionLog:
    """Thread-safe append-only JSON lines store for trading decisions."""

    def __init__(self, file_path: str | Path | None = None) -> None:
        self.file_path = Path(file_path) if file_path else _DEFAULT_PATH
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def append(self, record: dict[str, Any]) -> None:
        """Append a single decision record with an auto-injected timestamp."""
        record = dict(record)
        if "logged_at" not in record:
            record["logged_at"] = datetime.now(timezone.utc).isoformat()

        with self._lock:
            with open(self.file_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                fh.flush()

        logger.debug("DecisionLog appended %s", record.get("type", "record"))

    def read_all(self) -> list[dict[str, Any]]:
        """Read every line from the log file."""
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

    def last_n(self, n: int = 10) -> list[dict[str, Any]]:
        """Return the last *n* records efficiently."""
        all_records = self.read_all()
        return all_records[-n:]
