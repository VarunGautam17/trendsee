"""Base class for all trading strategies."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseStrategy(ABC):
    """Every strategy must implement ``evaluate()`` and expose metadata."""

    strategy_id: str = ""
    description: str = ""

    @abstractmethod
    def evaluate(
        self,
        snapshot: dict[str, Any],
        recent_context: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Evaluate the current indicator snapshot.

        Args:
            snapshot: canonical indicator JSON from FeatureEncoder.
            recent_context: list of the last N closed trade records.

        Returns:
            Signal dict with keys:
                - ``action``: "BUY", "SELL", or "HOLD"
                - ``confidence``: 0.0–1.0
                - ``reason``: human-readable rationale
        """
        ...
