"""Stop-loss and take-profit level calculator.

Uses ATR-based distance for dynamic SL/TP placement.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from src.utils.logger import get_logger

logger = get_logger("trendsee.execution.sltp")


class SLTPAllocator:
    """Compute SL and TP levels based on ATR or fallback percentage."""

    def __init__(self, atr_multiplier_sl: float = 1.5, atr_multiplier_tp: float = 3.0) -> None:
        self.sl_mult = atr_multiplier_sl
        self.tp_mult = atr_multiplier_tp

    def allocate(
        self,
        signal: dict[str, Any],
        price_series: dict[str, list[float]],
    ) -> dict[str, Any]:
        """Add stop_loss and take_profit to the signal.

        Returns a new dict with ``stop_loss``, ``take_profit``, ``atr`` keys.
        """
        action = signal["action"]
        entry = signal.get("entry_price", 0.0)

        atr = self._calc_atr(price_series)
        if atr <= 0:
            # Fallback to fixed percentage
            atr = entry * 0.01  # 1 % of entry price

        if action == "BUY":
            sl = entry - self.sl_mult * atr
            tp = entry + self.tp_mult * atr
        else:
            sl = entry + self.sl_mult * atr
            tp = entry - self.tp_mult * atr

        result = dict(signal)
        result["stop_loss"] = round(max(sl, 0.01), 2)
        result["take_profit"] = round(max(tp, 0.01), 2)
        result["atr"] = round(atr, 4)
        logger.debug("SL/TP for %s: entry=%.2f SL=%.2f TP=%.2f ATR=%.4f", action, entry, result["stop_loss"], result["take_profit"], atr)
        return result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _calc_atr(price_series: dict[str, list[float]]) -> float:
        """Calculate average true range from recent OHLC history."""
        highs = price_series.get("high", [])
        lows = price_series.get("low", [])
        closes = price_series.get("close", [])

        if len(highs) < 2 or len(lows) < 2 or len(closes) < 2:
            return 0.0

        # Use last 14 periods or whatever is available
        n = min(14, len(highs) - 1)
        trs = []
        for i in range(1, n + 1):
            idx = len(highs) - n + i - 1
            tr1 = highs[idx] - lows[idx]
            tr2 = abs(highs[idx] - closes[idx - 1])
            tr3 = abs(lows[idx] - closes[idx - 1])
            trs.append(max(tr1, tr2, tr3))

        return float(np.mean(trs)) if trs else 0.0
