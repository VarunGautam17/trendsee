"""Trendsee entry point.

Phase 5: default mode launches the Tkinter live control panel.
"""

from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.brain import Brain, ContextStore
from src.ai_layer import AILayer
from src.feedback import FeedbackLoop
from src.ingestion.binance_adapter import BinanceAdapter
from src.ingestion.capture_adapter import SyntheticGenerator
from src.orchestrator.shutdown_handler import ShutdownHandler
from src.orchestrator.trading_bot import TradingBot
from src.ui.tkinter_ui import TkinterUI
from src.utils.logger import get_logger

logger = get_logger("trendsee.main")


def main() -> None:
    import os

    # Build brain with offline AI and feedback loop
    brain = Brain(
        context_store=ContextStore(),
        ai_layer=AILayer(use_api=False),
        feedback_loop=FeedbackLoop(),
    )

    # Choose data source: live Binance (default) or synthetic for testing
    mode = os.getenv("TRENDSEE_MODE", "binance").lower()
    if mode == "synthetic":
        adapter = SyntheticGenerator()
        logger.info("Running in SYNTHETIC mode (set TRENDSEE_MODE=binance for live data)")
    else:
        adapter = BinanceAdapter(symbol="BTCUSDT", interval="1m", limit=100)
        logger.info("Running in LIVE BINANCE mode (BTC/USDT 1m candles)")

    bot = TradingBot(tick_interval=10.0, brain=brain, capture_adapter=adapter)
    shutdown = ShutdownHandler(bot)
    shutdown.register()

    ui = TkinterUI(bot=bot, shutdown_handler=shutdown)
    ui.run()


if __name__ == "__main__":
    main()
