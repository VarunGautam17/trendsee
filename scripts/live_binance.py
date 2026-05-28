"""Live trading bot using real Binance BTC/USDT data.

Runs continuously, fetching fresh 1-minute candles from Binance every
tick interval and making trading decisions based on real market data.

Press Ctrl+C to stop.

Usage::

    python scripts/live_binance.py
"""

from __future__ import annotations

import queue
import sys
import threading
import time
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.ai_layer import AILayer
from src.brain import Brain, ContextStore
from src.feedback import FeedbackLoop
from src.ingestion.binance_adapter import BinanceAdapter
from src.orchestrator.worker_thread import WorkerThread
from src.orchestrator.shutdown_handler import ShutdownHandler
from src.utils.logger import get_logger

logger = get_logger("trendsee.live_binance")


def main() -> None:
    print("=" * 60)
    print("  Trendsee Live Binance Trading Bot")
    print("  Symbol: BTCUSDT  |  Interval: 1m")
    print("  Press Ctrl+C to stop")
    print("=" * 60)

    # --- Setup ---
    shutdown = ShutdownHandler()
    ui_queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=100)

    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=False),
        feedback_loop=FeedbackLoop(),
    )

    adapter = BinanceAdapter(symbol="BTCUSDT", interval="1m", limit=100)

    worker = WorkerThread(
        ui_queue=ui_queue,
        shutdown_event=shutdown.event,
        brain=brain,
        tick_interval=10.0,  # 10 seconds between ticks (Binance 1m candles update every minute)
        capture_adapter=adapter,
    )

    # --- Stats printer ---
    def print_stats() -> None:
        while not shutdown.event.is_set():
            time.sleep(15)
            if shutdown.event.is_set():
                break
            snap = brain.context.snapshot()
            total = snap.winning_trades + snap.losing_trades
            wr = (snap.winning_trades / total * 100) if total else 0.0
            pnl = snap.realized_pnl + snap.unrealized_pnl
            print(
                f"\n  [LIVE] Equity=${snap.equity:,.2f}  "
                f"PnL=${pnl:+.2f}  Trades={total}  WinRate={wr:.1f}%  "
                f"DD={snap.max_drawdown:.1f}%\n"
            )

    printer = threading.Thread(target=print_stats, daemon=True)

    # --- Start ---
    worker.start()
    printer.start()

    print("\n  Bot started. Waiting for ticks...\n")

    try:
        while not shutdown.event.is_set():
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n\n  Stopping bot...")
    finally:
        shutdown.set()
        worker.join(timeout=10.0)

    print("\n" + "=" * 60)
    print("  Bot stopped")
    print("=" * 60)

    snap = brain.context.snapshot()
    total = snap.winning_trades + snap.losing_trades
    wr = (snap.winning_trades / total * 100) if total else 0.0
    print(f"  Final equity:    ${snap.equity:,.2f}")
    print(f"  Total trades:    {total}")
    print(f"  Win rate:        {wr:.1f}%")
    print(f"  Realized PnL:    ${snap.realized_pnl:+.2f}")
    print(f"  Max drawdown:    {snap.max_drawdown:.1f}%")
    print("=" * 60)


if __name__ == "__main__":
    main()
