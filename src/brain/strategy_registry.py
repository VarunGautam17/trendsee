"""Dynamic strategy registry.

Loads built-in strategies and any user-defined strategies from the
``src/brain/strategies/`` folder.
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from pathlib import Path
from typing import Any, Type

from src.brain.strategies.base import BaseStrategy
from src.utils.logger import get_logger

logger = get_logger("trendsee.brain.strategy_registry")

# Built-in strategies (always available)
_BUILT_INS = [
    "src.brain.strategies.ema_cross",
    "src.brain.strategies.vwap_bounce",
    "src.brain.strategies.pattern_breakout",
]


class StrategyRegistry:
    """Container for active trading strategies."""

    def __init__(self) -> None:
        self._strategies: dict[str, BaseStrategy] = {}
        self._load_built_ins()
        self._load_user_strategies()

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def _load_built_ins(self) -> None:
        for module_name in _BUILT_INS:
            self._load_module(module_name)

    def _load_user_strategies(self) -> None:
        """Auto-discover any extra strategy modules in src/brain/strategies/."""
        pkg_path = Path(__file__).parent / "strategies"
        for _, modname, _ in pkgutil.iter_modules([str(pkg_path)]):
            full_name = f"src.brain.strategies.{modname}"
            if full_name not in _BUILT_INS:
                self._load_module(full_name)

    def _load_module(self, module_name: str) -> None:
        try:
            module = importlib.import_module(module_name)
        except Exception as exc:
            logger.warning("Failed to import strategy module %s: %s", module_name, exc)
            return

        for _, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, BaseStrategy) and obj is not BaseStrategy:
                sid = getattr(obj, "strategy_id", obj.__name__)
                if sid in self._strategies:
                    logger.warning("Duplicate strategy_id '%s' from %s; keeping first.", sid, module_name)
                    continue
                try:
                    instance = obj()
                    self._strategies[sid] = instance
                    logger.info("Loaded strategy '%s' (%s)", sid, getattr(obj, "description", ""))
                except Exception as exc:
                    logger.warning("Failed to instantiate strategy %s: %s", sid, exc)

    # ------------------------------------------------------------------
    # Evaluation
    # ------------------------------------------------------------------

    def evaluate_all(
        self,
        snapshot: dict[str, Any],
        recent_context: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Run every strategy against the snapshot and return non-HOLD signals."""
        signals = []
        for sid, strategy in self._strategies.items():
            try:
                sig = strategy.evaluate(snapshot, recent_context)
                sig["strategy_id"] = sid
                if sig.get("action") != "HOLD":
                    signals.append(sig)
            except Exception as exc:
                logger.exception("Strategy '%s' crashed: %s", sid, exc)
                # Disable temporarily by not appending
        return signals

    def list_strategies(self) -> list[str]:
        return list(self._strategies.keys())

    def get_strategy(self, strategy_id: str) -> BaseStrategy | None:
        return self._strategies.get(strategy_id)
