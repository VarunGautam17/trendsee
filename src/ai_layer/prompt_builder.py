"""Convert indicator JSON into a concise textual prompt for Gemini."""

from __future__ import annotations

from typing import Any


class PromptBuilder:
    """Build a trading-prediction prompt from a canonical indicator snapshot."""

    @staticmethod
    def build(snapshot: dict[str, Any]) -> str:
        """Return a single-line prompt suitable for a generative model.

        Example output:
            "Price 145.32, EMA9 144.89, EMA21 143.50, EMA50 140.00,
             VWAP 144.00, BB upper 155.00, BB lower 140.00, RSI 58.2,
             Volume 500000, Patterns: bull_flag, ema_cross_up.
             Predict LONG, SHORT, or WAIT with confidence 0–1."
        """
        ind = snapshot.get("indicators", {})

        parts: list[str] = []
        if (v := ind.get("price")) is not None:
            parts.append(f"Price {v:.2f}")
        if (v := ind.get("ema_9")) is not None:
            parts.append(f"EMA9 {v:.2f}")
        if (v := ind.get("ema_21")) is not None:
            parts.append(f"EMA21 {v:.2f}")
        if (v := ind.get("ema_50")) is not None:
            parts.append(f"EMA50 {v:.2f}")
        if (v := ind.get("vwap")) is not None:
            parts.append(f"VWAP {v:.2f}")
        if (v := ind.get("bb_upper")) is not None:
            parts.append(f"BB upper {v:.2f}")
        if (v := ind.get("bb_lower")) is not None:
            parts.append(f"BB lower {v:.2f}")
        if (v := ind.get("rsi_14")) is not None:
            parts.append(f"RSI {v:.1f}")
        if (v := ind.get("volume")) is not None:
            parts.append(f"Volume {v}")

        patterns = ind.get("patterns_detected", [])
        if patterns:
            parts.append(f"Patterns: {', '.join(patterns)}")

        prompt = (
            ", ".join(parts)
            + ". Predict LONG, SHORT, or WAIT with confidence 0–1."
        )
        return prompt
