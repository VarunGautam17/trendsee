"""Headless live demo of Trendsee trading loop.

Runs 50 ticks with live console output (no GUI required).
Press Ctrl+C to stop early.
"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.brain import Brain, ContextStore
from src.ai_layer import AILayer
from src.feedback import FeedbackLoop
from src.orchestrator.trading_bot import TradingBot
from src.dashboard.analytics_engine import AnalyticsEngine

print("=" * 60)
print("  Trendsee Live Demo (Headless)")
print("  50 ticks @ 2s interval  |  Press Ctrl+C to stop")
print("=" * 60)

brain = Brain(
    context_store=ContextStore(),
    ai_layer=AILayer(use_api=False),
    feedback_loop=FeedbackLoop(),
)

bot = TradingBot(tick_interval=2.0, brain=brain)

# Print stats every 5 ticks
def stats_printer() -> None:
    while bot.is_running():
        time.sleep(10)
        if not bot.is_running():
            break
        snap = brain.context.snapshot()
        total = snap.winning_trades + snap.losing_trades
        wr = (snap.winning_trades / total * 100) if total else 0.0
        print(f"\n  [LIVE] Equity=${snap.equity:,.2f}  PnL=${snap.unrealized_pnl:+.2f}  Trades={total}  WinRate={wr:.1f}%\n")

printer = threading.Thread(target=stats_printer, daemon=True)

bot.start()
printer.start()

try:
    while bot.is_running() and bot._worker and bot._worker._sequence < 50:
        time.sleep(0.5)
except KeyboardInterrupt:
    print("\n\n  Stopping...")
finally:
    bot.stop()

print("\n" + "=" * 60)
print("  Demo complete")
print("=" * 60)

summary = AnalyticsEngine().summary()
print(f"  Total trades: {summary.get('total_trades', 0)}")
print(f"  Win rate: {summary.get('win_rate', 0)*100:.1f}%")
print(f"  Net PnL: {summary.get('net_pnl', 0):+.2f}")
print(f"  Max drawdown: {summary.get('max_drawdown_percent', 0):.2f}%")
print("=" * 60)
