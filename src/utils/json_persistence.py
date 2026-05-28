"""Thread-safe JSON read/write helpers with atomic temp-file + rename strategy."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

# Per-file-path locks to allow concurrent writes to different files
# while serializing access to the same file.
_LOCKS: dict[str, threading.Lock] = {}
_GLOBAL_LOCK = threading.Lock()


def _get_lock(path: str) -> threading.Lock:
    """Return the lock object for a given file path (singleton per path)."""
    with _GLOBAL_LOCK:
        if path not in _LOCKS:
            _LOCKS[path] = threading.Lock()
        return _LOCKS[path]


def read_json(file_path: str | Path, default: Any = None) -> Any:
    """Read and parse JSON from *file_path*.

    If the file does not exist or contains invalid JSON, returns *default*
    after logging the issue to stderr.
    """
    file_path = Path(file_path)
    if not file_path.exists():
        return default if default is not None else {}

    lock = _get_lock(str(file_path.resolve()))
    with lock:
        try:
            with open(file_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except json.JSONDecodeError:
            import sys
            print(f"[json_persistence] Corrupt JSON in {file_path}; returning default.", file=sys.stderr)
            return default if default is not None else {}


def write_json(file_path: str | Path, data: Any, indent: int = 2) -> None:
    """Write *data* as JSON to *file_path* atomically.

    Uses a temporary file + os.replace() so readers never see a partially
    written file.  Parent directories are created automatically.
    """
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    resolved = str(file_path.resolve())
    lock = _get_lock(resolved)

    with lock:
        tmp_path = file_path.with_suffix(file_path.suffix + ".tmp")
        try:
            with open(tmp_path, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=indent, ensure_ascii=False)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(str(tmp_path), resolved)
        except OSError as exc:
            import sys
            print(f"[json_persistence] Write failed for {file_path}: {exc}", file=sys.stderr)
            # Cleanup partial temp file if it exists
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            raise
