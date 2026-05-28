"""Visual line detection for EMA and VWAP lines.

Uses colour masking (HSV) to isolate the known indicator lines drawn by
SyntheticGenerator, then extracts their pixel paths and maps them back to
price values.
"""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from src.utils.logger import get_logger

logger = get_logger("trendsee.analysis.line_detector")

# HSV colour ranges tuned to the palette used in capture_adapter.py
# (Hue 0-179 in OpenCV, Saturation 0-255, Value 0-255)
_HSV_RANGES: dict[str, tuple[np.ndarray, np.ndarray]] = {
    "ema_9": (
        np.array([10, 150, 150]),   # orange
        np.array([25, 255, 255]),
    ),
    "ema_21": (
        np.array([75, 150, 150]),   # teal
        np.array([95, 255, 255]),
    ),
    "ema_50": (
        np.array([140, 100, 100]),  # purple
        np.array([170, 255, 255]),
    ),
    "vwap": (
        np.array([20, 150, 150]),   # yellow
        np.array([35, 255, 255]),
    ),
}


class LineDetector:
    """Detect EMA and VWAP lines from a preprocessed chart image."""

    def detect(self, preprocessed: dict[str, Any]) -> dict[str, Any]:
        """Extract line values from the preprocessed image.

        Returns a dict with keys like ``ema_9``, ``ema_21``, ``ema_50``,
        ``vwap`` plus a ``confidence`` score.
        """
        if not preprocessed.get("valid"):
            logger.warning("Preprocessor reported invalid image; skipping line detection.")
            return self._empty_result()

        hsv = preprocessed["hsv"]
        height = hsv.shape[0]

        # The main price panel occupies roughly the top 65 % of the image
        # (below the title / above the volume panel).
        panel_top = int(height * 0.05)
        panel_bottom = int(height * 0.65)
        panel_hsv = hsv[panel_top:panel_bottom, :]

        result: dict[str, Any] = {"confidence": 0.0}
        valid_detections = 0

        for name, (lower, upper) in _HSV_RANGES.items():
            mask = cv2.inRange(panel_hsv, lower, upper)  # type: ignore[name-defined]
            line_y = self._extract_line_y(mask)

            if line_y is not None and len(line_y) > 0:
                # The last (rightmost) value represents the current indicator value
                value = self._pixel_y_to_price(line_y[-1], panel_top, panel_bottom)
                result[name] = round(float(value), 2)
                valid_detections += 1
                logger.debug("Detected %s = %.2f", name, value)
            else:
                result[name] = None
                logger.debug("No line detected for %s", name)

        # Confidence = fraction of expected lines found
        result["confidence"] = valid_detections / len(_HSV_RANGES)
        return result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_line_y(mask: np.ndarray) -> np.ndarray | None:
        """Given a binary mask, return the y-coordinate of the brightest
        pixel in each column (assumes the line spans horizontally)."""
        h, w = mask.shape
        ys = np.full(w, -1, dtype=np.int32)
        for col in range(w):
            col_data = mask[:, col]
            bright = np.where(col_data > 128)[0]
            if len(bright) > 0:
                ys[col] = int(np.median(bright))
        # Keep only columns where we found pixels
        valid = ys >= 0
        if not np.any(valid):
            return None
        return ys[valid]

    @staticmethod
    def _pixel_y_to_price(y_pixel: int, panel_top: int, panel_bottom: int) -> float:
        """Map a pixel y-coordinate inside the price panel to a nominal price.

        For the simulated chart the panel spans an arbitrary vertical range.
        We normalise to a 0-1 ratio and scale to a typical price band.
        """
        panel_height = panel_bottom - panel_top
        ratio = 1.0 - (y_pixel / panel_height)  # invert: top = high price
        # Map to a nominal 50-250 price band (matches generator start range)
        return 50.0 + ratio * 200.0

    @staticmethod
    def _empty_result() -> dict[str, Any]:
        return {
            "ema_9": None,
            "ema_21": None,
            "ema_50": None,
            "vwap": None,
            "confidence": 0.0,
        }
