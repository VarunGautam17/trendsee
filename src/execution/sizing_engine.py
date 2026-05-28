"""Position sizing engine.

Risks a fixed percentage of current equity per trade.
"""

from __future__ import annotations

from typing import Any

from src.brain.context_store import ContextStore
from src.utils.logger import get_logger

logger = get_logger("trendsee.execution.sizing")


class SizingEngine:
    """Determine position size based on account equity and max risk %."""

    def __init__(
        self,
        context_store: ContextStore,
        risk_percent: float = 1.0,
    ) -> None:
        self.context = context_store
        self.risk_pct = risk_percent

    def size(self, signal: dict[str, Any]) -> dict[str, Any]:
        """Add ``position_size`` to the signal.

        Position size = (equity * risk_pct) / (|entry - SL|)
        """
        snap = self.context.snapshot()
        equity = snap.equity
        entry = signal.get("entry_price", 0.0)
        sl = signal.get("stop_loss", 0.0)

        risk_amount = equity * (self.risk_pct / 100.0)
        price_risk = abs(entry - sl)

        if price_risk == 0:
            position_size = 0.0
        else:
            position_size = risk_amount / price_risk

        result = dict(signal)
        result["position_size"] = round(position_size, 4)
        result["risk_amount"] = round(risk_amount, 2)
        logger.debug(
            "Sized %s: equity=%.2f risk_pct=%.2f%% -> size=%.4f",
            signal.get("action"), equity, self.risk_pct, position_size,
        )
        return result
