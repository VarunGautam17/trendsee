"""Deterministic fallback engine for AI predictions.

Mirrors the API contract so the Brain can consume it interchangeably.
Used when the Gemini API is unavailable, rate-limited, or the user
opts for offline mode.

Rules:
- LONG if ema_9 > ema_21 and rsi_14 < 70 and price > vwap
- SHORT if ema_9 < ema_21 and rsi_14 > 30 and price < vwap
- WAIT otherwise
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.utils.logger import get_logger

logger = get_logger("trendsee.ai.fallback")


class FallbackEngine:
    """Deterministic AI prediction fallback."""

    def predict(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        """Return a prediction dict matching the API contract."""
        ind = snapshot.get("indicators", {})

        price = ind.get("price")
        ema_9 = ind.get("ema_9")
        ema_21 = ind.get("ema_21")
        ema_50 = ind.get("ema_50")
        rsi = ind.get("rsi_14")
        vwap = ind.get("vwap")
        patterns = ind.get("patterns_detected", [])

        confidence = 0.5
        reasons: list[str] = []

        # Base trend check
        if ema_9 is not None and ema_21 is not None:
            if ema_9 > ema_21:
                reasons.append("EMA9 > EMA21 (bullish bias)")
                confidence += 0.1
            else:
                reasons.append("EMA9 < EMA_21 (bearish bias)")
                confidence -= 0.1

        if ema_50 is not None and price is not None:
            if price > ema_50:
                reasons.append("Price > EMA50 (uptrend)")
                confidence += 0.05
            else:
                reasons.append("Price < EMA50 (downtrend)")
                confidence -= 0.05

        # RSI moderation
        if rsi is not None:
            if rsi < 30:
                reasons.append(f"RSI {rsi:.1f} oversold → LONG bias")
                confidence += 0.15
            elif rsi > 70:
                reasons.append(f"RSI {rsi:.1f} overbought → SHORT bias")
                confidence -= 0.15
            else:
                reasons.append(f"RSI {rsi:.1f} neutral")

        # VWAP alignment
        if vwap is not None and price is not None:
            if price > vwap:
                reasons.append("Price > VWAP")
                confidence += 0.05
            else:
                reasons.append("Price < VWAP")
                confidence -= 0.05

        # Pattern boost
        bullish = {"bull_flag", "ema_cross_up", "double_bottom", "resistance_break"}
        bearish = {"bear_flag", "ema_cross_down", "double_top", "support_break"}
        has_bull = any(p in bullish for p in patterns)
        has_bear = any(p in bearish for p in patterns)
        if has_bull:
            reasons.append("Bullish pattern detected")
            confidence += 0.1
        if has_bear:
            reasons.append("Bearish pattern detected")
            confidence -= 0.1

        # Resolve
        confidence = round(max(0.0, min(1.0, confidence)), 2)
        if confidence >= 0.55:
            prediction = "LONG"
        elif confidence <= 0.45:
            prediction = "SHORT"
        else:
            prediction = "WAIT"
            confidence = 0.5

        rationale = "; ".join(reasons) if reasons else "No strong signal"

        logger.debug("Fallback prediction: %s (conf=%.2f) — %s", prediction, confidence, rationale)
        return {
            "prediction": prediction,
            "confidence": confidence,
            "rationale": rationale,
            "source": "fallback_engine",
        }


# ---------------------------------------------------------------------------
# CLI smoke-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    engine = FallbackEngine()
    test_snapshot = {
        "indicators": {
            "price": 150.0,
            "ema_9": 149.5,
            "ema_21": 148.0,
            "ema_50": 145.0,
            "rsi_14": 55.0,
            "vwap": 148.5,
            "volume": 500000,
            "patterns_detected": ["bull_flag", "ema_cross_up"],
        }
    }
    result = engine.predict(test_snapshot)
    print(result)
