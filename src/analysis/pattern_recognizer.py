"""Rule-based pattern recognition.

Operates on the price series extracted (or provided) from the chart.
For the simulated environment the full OHLC history is available via the
generator metadata; in a real deployment this would operate on values
reconstructed from the image or a connected data feed.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from src.utils.logger import get_logger

logger = get_logger("trendsee.analysis.pattern_recognizer")


class PatternRecognizer:
    """Detect trading patterns from a price series."""

    def recognize(
        self,
        price_series: dict[str, list[float]],
        indicators: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Analyse the price series and return detected patterns.

        Args:
            price_series: dict with keys ``open``, ``high``, ``low``, ``close``,
                ``ema_9``, ``ema_21``, etc. (lists of floats).
            indicators: optional pre-computed indicator snapshot.

        Returns:
            List of pattern dicts: ``[{pattern_id, confidence, type}, ...]``
        """
        if not price_series or "close" not in price_series:
            logger.warning("No price series provided; no patterns detected.")
            return []

        close = np.array(price_series["close"])
        ema_9 = np.array(price_series.get("ema_9", []))
        ema_21 = np.array(price_series.get("ema_21", []))

        patterns: list[dict[str, Any]] = []

        n = len(close)
        if n < 10:
            return patterns

        # --- EMA crosses ---
        if len(ema_9) >= 2 and len(ema_21) >= 2:
            if ema_9[-2] <= ema_21[-2] and ema_9[-1] > ema_21[-1]:
                patterns.append({"pattern_id": "ema_cross_up", "confidence": 0.85, "type": "trend"})
            elif ema_9[-2] >= ema_21[-2] and ema_9[-1] < ema_21[-1]:
                patterns.append({"pattern_id": "ema_cross_down", "confidence": 0.85, "type": "trend"})

        # --- Flag detection (last 10 candles) ---
        w = close[-10:]
        trend = np.polyfit(np.arange(len(w)), w, 1)[0]
        baseline = np.mean(w)
        if baseline > 0:
            rel_trend = trend / baseline
            if rel_trend > 0.02:
                patterns.append({"pattern_id": "bull_flag", "confidence": 0.75, "type": "continuation"})
            elif rel_trend < -0.02:
                patterns.append({"pattern_id": "bear_flag", "confidence": 0.75, "type": "continuation"})

        # --- Double top / bottom (last 20 candles) ---
        if n >= 20:
            w20 = close[-20:]
            sorted_peaks = np.argsort(w20)[-3:]
            if len(sorted_peaks) >= 2:
                p1, p2 = w20[sorted_peaks[0]], w20[sorted_peaks[1]]
                if abs(p1 - p2) / np.mean([p1, p2]) < 0.025:
                    patterns.append({"pattern_id": "double_top", "confidence": 0.65, "type": "reversal"})

            sorted_troughs = np.argsort(w20)[:3]
            if len(sorted_troughs) >= 2:
                t1, t2 = w20[sorted_troughs[0]], w20[sorted_troughs[1]]
                if abs(t1 - t2) / np.mean([t1, t2]) < 0.025:
                    patterns.append({"pattern_id": "double_bottom", "confidence": 0.65, "type": "reversal"})

        # --- Support / resistance break (simple heuristic) ---
        if n >= 15:
            recent_high = np.max(close[-15:-5])
            recent_low = np.min(close[-15:-5])
            if close[-1] > recent_high * 1.01:
                patterns.append({"pattern_id": "resistance_break", "confidence": 0.60, "type": "breakout"})
            elif close[-1] < recent_low * 0.99:
                patterns.append({"pattern_id": "support_break", "confidence": 0.60, "type": "breakout"})

        logger.debug("Detected patterns: %s", [p["pattern_id"] for p in patterns])
        return patterns
