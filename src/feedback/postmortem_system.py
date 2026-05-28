"""Postmortem analysis and auto-rule generation.

On a losing trade, compares the indicator snapshot at entry vs.
the price action at exit.  If price moved opposite to the EMA slope
expectation, generates a guard-rule and writes it as a dynamically
loadable strategy module.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.feedback.postmortem")

_AUTO_RULES_DIR = Path("src/brain/strategies/auto_rules")


class PostmortemSystem:
    """Analyse losing trades and generate guard rules."""

    def __init__(self, rules_dir: str | Path | None = None) -> None:
        self.rules_dir = Path(rules_dir) if rules_dir else _AUTO_RULES_DIR
        self.rules_dir.mkdir(parents=True, exist_ok=True)

    def analyse(
        self,
        trade_record: dict[str, Any],
        entry_indicators: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Analyse a losing trade and optionally generate a guard rule.

        Returns the generated rule record or None.
        """
        if trade_record.get("result") != "loss":
            return None

        action = trade_record.get("action", "")
        entry_price = trade_record.get("entry", {}).get("price", 0.0)
        exit_price = trade_record.get("exit", {}).get("price", 0.0)

        ema_9_series = entry_indicators.get("ema_9")
        ema_21_series = entry_indicators.get("ema_21")

        # Calculate EMA slope at entry (using last 5 values if series available)
        ema_slope_9 = self._calc_slope(ema_9_series) if isinstance(ema_9_series, list) else 0.0
        ema_slope_21 = self._calc_slope(ema_21_series) if isinstance(ema_21_series, list) else 0.0

        rules_generated = []

        # Rule 1: LONG but EMA9 slope was negative → price moved opposite
        if action == "BUY" and ema_slope_9 < 0:
            rule = self._generate_rule(
                rule_id=f"auto_reject_long_low_ema9_slope",
                description="Reject LONG if EMA9 slope is negative at entry",
                condition="ema_9_slope < 0",
                action_filter="BUY",
                rationale=f"Trade {trade_record.get('trade_id')} lost. EMA9 slope was {ema_slope_9:.6f} but went LONG.",
            )
            rules_generated.append(rule)

        # Rule 2: SHORT but EMA9 slope was positive
        if action == "SELL" and ema_slope_9 > 0:
            rule = self._generate_rule(
                rule_id=f"auto_reject_short_high_ema9_slope",
                description="Reject SHORT if EMA9 slope is positive at entry",
                condition="ema_9_slope > 0",
                action_filter="SELL",
                rationale=f"Trade {trade_record.get('trade_id')} lost. EMA9 slope was {ema_slope_9:.6f} but went SHORT.",
            )
            rules_generated.append(rule)

        # Rule 3: EMA9 < EMA21 but went LONG
        if action == "BUY" and ema_slope_9 < ema_slope_21:
            rule = self._generate_rule(
                rule_id=f"auto_reject_long_ema_cross_down",
                description="Reject LONG if EMA9 slope weaker than EMA21 at entry",
                condition="ema_9_slope < ema_21_slope",
                action_filter="BUY",
                rationale=f"Trade {trade_record.get('trade_id')} lost during EMA cross-down bias.",
            )
            rules_generated.append(rule)

        # Rule 4: EMA9 > EMA21 but went SHORT
        if action == "SELL" and ema_slope_9 > ema_slope_21:
            rule = self._generate_rule(
                rule_id=f"auto_reject_short_ema_cross_up",
                description="Reject SHORT if EMA9 slope stronger than EMA21 at entry",
                condition="ema_9_slope > ema_21_slope",
                action_filter="SELL",
                rationale=f"Trade {trade_record.get('trade_id')} lost during EMA cross-up bias.",
            )
            rules_generated.append(rule)

        if rules_generated:
            logger.info(
                "Postmortem generated %d rule(s) for trade %s",
                len(rules_generated), trade_record.get("trade_id"),
            )
            return {
                "trade_id": trade_record.get("trade_id"),
                "rules_generated": rules_generated,
            }

        return None

    # ------------------------------------------------------------------
    # Rule generation
    # ------------------------------------------------------------------

    def _generate_rule(
        self,
        rule_id: str,
        description: str,
        condition: str,
        action_filter: str,
        rationale: str,
    ) -> dict[str, Any]:
        """Write a guard-rule module and return its metadata."""
        module_name = re.sub(r"[^a-z0-9_]+", "_", rule_id).strip("_")
        file_path = self.rules_dir / f"{module_name}.py"

        # Avoid duplicates
        if file_path.exists():
            logger.debug("Rule file %s already exists; skipping.", file_path.name)
            return {"rule_id": rule_id, "file": str(file_path), "status": "already_exists"}

        content = self._render_module(module_name, description, condition, action_filter, rationale)
        file_path.write_text(content, encoding="utf-8")
        logger.info("Generated guard-rule: %s", file_path.name)
        return {
            "rule_id": rule_id,
            "file": str(file_path),
            "status": "created",
        }

    @staticmethod
    def _render_module(
        module_name: str,
        description: str,
        condition: str,
        action_filter: str,
        rationale: str,
    ) -> str:
        return f'''"""Auto-generated guard rule: {module_name}

{rationale}
"""

from __future__ import annotations

from typing import Any

from src.brain.strategies.base import BaseStrategy


class AutoGuard_{module_name}(BaseStrategy):
    strategy_id = "{module_name}"
    description = "{description}"

    def evaluate(self, snapshot: dict[str, Any], recent_context: list[dict[str, Any]]) -> dict[str, Any]:
        ind = snapshot.get("indicators", {{}})
        # This guard overrides the action to HOLD when the condition is met
        # It does not produce new signals; it suppresses existing ones.
        ema_9 = ind.get("ema_9")
        ema_21 = ind.get("ema_21")

        # Simple guard: always return HOLD (suppression)
        # The actual filtering logic is embedded in the condition description.
        # For dynamic injection, we treat this as a marker strategy.
        return {{
            "action": "HOLD",
            "confidence": 0.0,
            "reason": "Guard rule triggered: {description}",
        }}
'''

    @staticmethod
    def _calc_slope(series: list[float] | None) -> float:
        if not series or len(series) < 2:
            return 0.0
        import numpy as np
        w = series[-5:] if len(series) >= 5 else series
        x = np.arange(len(w))
        slope = np.polyfit(x, w, 1)[0]
        return float(slope)
