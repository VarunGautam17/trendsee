"""Unit tests for src.utils.json_persistence.

Phase 0 verification: thread-safe concurrent writes must not corrupt JSON.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

# Ensure project root is on sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.utils import json_persistence as jp


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _random_data(thread_id: int, iteration: int) -> dict:
    return {
        "thread_id": thread_id,
        "iteration": iteration,
        "uuid": str(uuid.uuid4()),
        "timestamp": time.time(),
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_atomic_write_creates_file() -> None:
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "test.json"
        assert not path.exists()
        jp.write_json(path, {"hello": "world"})
        assert path.exists()
        data = jp.read_json(path)
        assert data == {"hello": "world"}


def test_read_missing_returns_default() -> None:
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "missing.json"
        assert jp.read_json(path) == {}
        assert jp.read_json(path, default=[]) == []


def test_read_corrupt_returns_default() -> None:
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "corrupt.json"
        path.write_text("{not json", encoding="utf-8")
        data = jp.read_json(path, default=None)
        assert data == {}


def test_concurrent_writes_no_corruption() -> None:
    """Phase 0 verification: 10 threads write different objects concurrently.

    After 100 iterations the file must always contain valid JSON.
    """
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "concurrent.json"
        errors: list[str] = []
        lock = threading.Lock()

        def worker(thread_id: int) -> None:
            for i in range(100):
                payload = _random_data(thread_id, i)
                try:
                    jp.write_json(path, payload)
                except Exception as exc:
                    with lock:
                        errors.append(f"thread {thread_id} iter {i}: {exc}")
                    continue

                # Immediately read back and validate
                try:
                    loaded = jp.read_json(path)
                    if loaded is None:
                        with lock:
                            errors.append(f"thread {thread_id} iter {i}: read returned None")
                        continue
                    if not isinstance(loaded, dict):
                        with lock:
                            errors.append(f"thread {thread_id} iter {i}: not a dict")
                        continue
                    if "uuid" not in loaded:
                        with lock:
                            errors.append(f"thread {thread_id} iter {i}: missing uuid")
                except Exception as exc:
                    with lock:
                        errors.append(f"thread {thread_id} iter {i} read exc: {exc}")

        threads = [threading.Thread(target=worker, args=(tid,)) for tid in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"Concurrent write test failed with errors:\n" + "\n".join(errors[:20])


def test_write_creates_parent_directories() -> None:
    with tempfile.TemporaryDirectory() as td:
        nested = Path(td) / "a" / "b" / "c" / "deep.json"
        assert not nested.parent.exists()
        jp.write_json(nested, {"value": 42})
        assert nested.exists()


def test_overwrite_existing() -> None:
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "overwrite.json"
        jp.write_json(path, {"version": 1})
        jp.write_json(path, {"version": 2})
        data = jp.read_json(path)
        assert data == {"version": 2}


if __name__ == "__main__":
    # Manual run (no pytest required)
    test_atomic_write_creates_file()
    print("PASS: test_atomic_write_creates_file")

    test_read_missing_returns_default()
    print("PASS: test_read_missing_returns_default")

    test_read_corrupt_returns_default()
    print("PASS: test_read_corrupt_returns_default")

    test_concurrent_writes_no_corruption()
    print("PASS: test_concurrent_writes_no_corruption")

    test_write_creates_parent_directories()
    print("PASS: test_write_creates_parent_directories")

    test_overwrite_existing()
    print("PASS: test_overwrite_existing")

    print("\nAll Phase 0 tests passed.")
