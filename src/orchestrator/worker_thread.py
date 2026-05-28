"""Worker thread: runs one full tick pipeline.

Pipeline per tick:
    1. Capture (synthetic chart)
    2. Analysis (visual feature extraction)
    3. AI prediction (cache → API → fallback)
    4. Brain decision (evaluate strategies, risk, execution, simulation)
    5. Feedback (RL update, pattern DB, postmortem on close)

Pushes log lines and stats snapshots into a UISyncQueue.
"""

from __future__ import annotations

import queue
import sys
import threading
import time
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.ai_layer import AILayer
from src.analysis.pipeline import AnalysisPipeline
from src.brain import Brain, ContextStore
from src.feedback import FeedbackLoop
from src.ingestion.capture_adapter import SyntheticGenerator
from src.utils.logger import get_logger

CaptureAdapter = Any  # duck-type: needs generate_chart(sequence_id) -> (Path, dict)

logger = get_logger("trendsee.worker")

# Configurable tick interval from env or default
import os

_TICK_INTERVAL = int(os.getenv("DEV_MODE_TICK_INTERVAL", "10"))


class WorkerThread(threading.Thread):
    """Background worker that executes the full trading loop."""

    def __init__(
        self,
        ui_queue: queue.Queue[dict[str, Any]],
        shutdown_event: threading.Event,
        brain: Brain | None = None,
        tick_interval: float = _TICK_INTERVAL,
        capture_adapter: CaptureAdapter | None = None,
    ) -> None:
        super().__init__(name="TradingWorker", daemon=True)
        self.ui_queue = ui_queue
        self.shutdown_event = shutdown_event
        self.tick_interval = tick_interval
        self._sequence = 0

        # Pipeline components
        self.capture_adapter = capture_adapter or SyntheticGenerator()
        self.analysis_pipeline = AnalysisPipeline()
        self.brain = brain or Brain(
            context_store=ContextStore(),
            ai_layer=AILayer(use_api=False),  # offline by default
            feedback_loop=FeedbackLoop(),
        )

    def run(self) -> None:
        """Main loop: tick until shutdown_event is set."""
        logger.info("Worker thread started (tick interval=%.1fs).", self.tick_interval)
        self._push_log("INFO", "Worker thread started.")
        self._push_stats()

        while not self.shutdown_event.is_set():
            tick_start = time.time()
            self._tick()

            # Sleep until next tick
            elapsed = time.time() - tick_start
            sleep_time = max(0.0, self.tick_interval - elapsed)
            if sleep_time > 0:
                self.shutdown_event.wait(timeout=sleep_time)

        logger.info("Worker thread exiting gracefully.")
        self._push_log("INFO", "Worker thread stopped.")
        self._push_stats()

    def manual_tick(self) -> dict[str, Any] | None:
        """Execute a single tick synchronously (for Manual Cycle)."""
        return self._tick()

    # ------------------------------------------------------------------
    # Tick
    # ------------------------------------------------------------------

    def _tick(self) -> dict[str, Any] | None:
        """Execute one full pipeline iteration."""
        self._sequence += 1
        seq = self._sequence

        try:
            # 1. Capture
            img_path, metadata = self.capture_adapter.generate_chart(
                sequence_id=seq,
            )
            self._push_log("DEBUG", f"Captured chart seq={seq} → {img_path.name}")

            # 2. Analysis
            snapshot = self.analysis_pipeline.run(img_path, metadata)
            price = snapshot.get("indicators", {}).get("price", 0.0)
            patterns = snapshot.get("indicators", {}).get("patterns_detected", [])
            self._push_log(
                "INFO",
                f"Analysis seq={seq}: price={price:.2f} patterns={patterns}",
            )

            # 3. Brain (includes AI prediction, execution, simulation)
            price_series = metadata.get("price_series", {})
            timestamp = metadata.get("timestamp", "")
            closed_trade = self.brain.evaluate(
                snapshot=snapshot,
                price_series=price_series,
                current_price=price,
                timestamp=timestamp,
                sequence_id=seq,
            )

            if closed_trade:
                self._push_log(
                    "INFO",
                    f"Closed trade {closed_trade.get('trade_id')} "
                    f"result={closed_trade.get('result')} pnl={closed_trade.get('pnl', 0.0):.2f}",
                )

            # Push updated stats after every tick
            self._push_stats()
            return closed_trade

        except Exception as exc:
            logger.exception("Tick %d failed: %s", seq, exc)
            self._push_log("ERROR", f"Tick {seq} failed: {exc}")
            return None

    # ------------------------------------------------------------------
    # UI helpers
    # ------------------------------------------------------------------

    def _push_log(self, level: str, message: str) -> None:
        try:
            self.ui_queue.put_nowait({"type": "log", "level": level, "message": message})
        except queue.Full:
            pass

    def _push_stats(self) -> None:
        """Snapshot current portfolio / strategy stats."""
        ctx = self.brain.context
        snap = ctx.snapshot()

        # Per-strategy confidence
        fb = self.brain.feedback_loop
        conf_scores: dict[str, float] = {}
        if fb is not None:
            for sid, entry in fb.confidence.all_scores().items():
                conf_scores[sid] = entry.get("confidence", 0.5)

        # Win rate from snapshot
        total = snap.winning_trades + snap.losing_trades
        win_rate = (snap.winning_trades / total * 100) if total > 0 else 0.0

        # Last trade info from feedback loop outcome log (last entry)
        last_trade = None
        if fb is not None:
            outcomes = fb.outcome_log.last_n(1)
            if outcomes:
                last_trade = outcomes[0]

        self._push_log("DEBUG", f"Equity={snap.equity:.2f} PnL={snap.unrealized_pnl:.2f} WinRate={win_rate:.1f}%")

        try:
            self.ui_queue.put_nowait({
                "type": "stats",
                "equity": snap.equity,
                "cash": snap.cash,
                "open_pnl": snap.unrealized_pnl,
                "total_trades": total,
                "win_rate": round(win_rate, 1),
                "last_trade": last_trade,
                "confidence_scores": conf_scores,
                "sequence": self._sequence,
            })
        except queue.Full:
            pass
