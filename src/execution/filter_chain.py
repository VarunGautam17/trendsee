"""Technical filter layer.

Rejects low-quality signals based on RSI extremes and Bollinger Band
position.
"""

from __future__ import annotations

from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.execution.filter")


class FilterChain:
    """Apply technical filters to raw signals."""

    def filter(self, signal: dict[str, Any], indicators: dict[str, Any]) -> dict[str, Any] | None:
        """Return the signal if it passes all filters, otherwise None."""
        action = signal.get("action")
        rsi = indicators.get("rsi_14")
        price = indicators.get("price")
        bb_upper = indicators.get("bb_upper")
        bb_lower = indicators.get("bb_lower")

        # RSI filter
        if action == "BUY" and rsi is not None and rsi > 70:
            logger.info("Filter rejected LONG: RSI=%.2f > 70 (overbought)", rsi)
            return None
        if action == "SELL" and rsi is not None and rsi < 30:
            logger.info("Filter rejected SHORT: RSI=%.2f < 30 (oversold)", rsi)
            return None

        # Bollinger Band filter
        if action == "BUY" and bb_upper is not None and price is not None and price > bb_upper:
            logger.info("Filter rejected LONG: price=%.2f above BB upper=%.2f", price, bb_upper)
            return None
        if action == "SELL" and bb_lower is not None and price is not None and price < bb_lower:
            logger.info("Filter rejected SHORT: price=%.2f below BB lower=%.2f", price, bb_lower)
            return None

        logger.debug("Filter chain passed for %s signal.", action)
        return signal
