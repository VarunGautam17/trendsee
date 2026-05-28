"""Bollinger Band and RSI detection from chart screenshots.

Uses colour masking on the main price panel for BB bands and crops the
lower RSI sub-panel to extract the current oscillator value.
"""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from src.utils.logger import get_logger

logger = get_logger("trendsee.analysis.band_detector")

# HSV ranges for BB bands (same palette as capture_adapter)
_BB_UPPER_RANGE = (np.array([0, 150, 150]), np.array([10, 255, 255]))   # red
_BB_LOWER_RANGE = (np.array([35, 150, 150]), np.array([85, 255, 255]))   # green
_RSI_LINE_RANGE = (np.array([10, 120, 120]), np.array([30, 255, 255]))   # orange-ish


class BandDetector:
    """Detect BB boundaries and RSI value from a preprocessed chart."""

    def detect(self, preprocessed: dict[str, Any]) -> dict[str, Any]:
        if not preprocessed.get("valid"):
            logger.warning("Invalid image; skipping band detection.")
            return self._empty_result()

        hsv = preprocessed["hsv"]
        height, width = hsv.shape[:2]

        # Price panel (top ~65%)
        panel_top = int(height * 0.05)
        panel_bottom = int(height * 0.65)
        panel_hsv = hsv[panel_top:panel_bottom, :]

        # RSI panel (bottom ~15%)
        rsi_top = int(height * 0.82)
        rsi_bottom = int(height * 0.97)
        rsi_hsv = hsv[rsi_top:rsi_bottom, :]

        result: dict[str, Any] = {"confidence": 0.0}
        valid = 0

        # --- BB Upper ---
        val = self._detect_band_line(panel_hsv, _BB_UPPER_RANGE)
        if val is not None:
            result["bb_upper"] = round(float(val), 2)
            valid += 1
        else:
            result["bb_upper"] = None

        # --- BB Lower ---
        val = self._detect_band_line(panel_hsv, _BB_LOWER_RANGE)
        if val is not None:
            result["bb_lower"] = round(float(val), 2)
            valid += 1
        else:
            result["bb_lower"] = None

        # --- RSI ---
        val = self._detect_rsi(rsi_hsv)
        if val is not None:
            result["rsi_14"] = round(float(val), 2)
            valid += 1
        else:
            result["rsi_14"] = None

        result["confidence"] = valid / 3.0
        return result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _detect_band_line(panel_hsv: np.ndarray, hsv_range: tuple) -> float | None:
        mask = cv2.inRange(panel_hsv, hsv_range[0], hsv_range[1])  # type: ignore[name-defined]
        ys = BandDetector._extract_line_y(mask)
        if ys is None or len(ys) == 0:
            return None
        # Map pixel y back to nominal price (same formula as LineDetector)
        h = panel_hsv.shape[0]
        ratio = 1.0 - (np.median(ys[-10:]) / h)
        return 50.0 + ratio * 200.0

    @staticmethod
    def _detect_rsi(rsi_hsv: np.ndarray) -> float | None:
        """Extract the RSI line value from the RSI sub-panel.

        The RSI panel spans 0-100 vertically.  We find the line and map
        its pixel position directly to the 0-100 scale.
        """
        mask = cv2.inRange(rsi_hsv, _RSI_LINE_RANGE[0], _RSI_LINE_RANGE[1])  # type: ignore[name-defined]
        ys = BandDetector._extract_line_y(mask)
        if ys is None or len(ys) == 0:
            return None
        h = rsi_hsv.shape[0]
        ratio = 1.0 - (np.median(ys[-10:]) / h)
        # Clamp to valid RSI range
        return max(0.0, min(100.0, ratio * 100.0))

    @staticmethod
    def _extract_line_y(mask: np.ndarray) -> np.ndarray | None:
        h, w = mask.shape
        ys = np.full(w, -1, dtype=np.int32)
        for col in range(w):
            bright = np.where(mask[:, col] > 128)[0]
            if len(bright) > 0:
                ys[col] = int(np.median(bright))
        valid = ys >= 0
        if not np.any(valid):
            return None
        return ys[valid]

    @staticmethod
    def _empty_result() -> dict[str, Any]:
        return {
            "bb_upper": None,
            "bb_lower": None,
            "rsi_14": None,
            "confidence": 0.0,
        }
