"""Volume extraction from chart screenshots.

Crops the volume sub-panel and measures the height of the last bar
to estimate relative volume.
"""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from src.utils.logger import get_logger

logger = get_logger("trendsee.analysis.volume_parser")

# Volume bars are blue-ish in the synthetic chart
_VOLUME_COLOR_RANGE = (
    np.array([90, 100, 100]),   # blueish lower
    np.array([130, 255, 255]),  # blueish upper
)


class VolumeParser:
    """Extract volume information from the preprocessed chart."""

    def parse(self, preprocessed: dict[str, Any]) -> dict[str, Any]:
        if not preprocessed.get("valid"):
            logger.warning("Invalid image; skipping volume parsing.")
            return {"volume": None, "confidence": 0.0}

        hsv = preprocessed["hsv"]
        height = hsv.shape[0]

        # Volume panel sits between ~65% and ~82% of image height
        vol_top = int(height * 0.65)
        vol_bottom = int(height * 0.82)
        vol_hsv = hsv[vol_top:vol_bottom, :]

        mask = cv2.inRange(vol_hsv, _VOLUME_COLOR_RANGE[0], _VOLUME_COLOR_RANGE[1])  # type: ignore[name-defined]

        # Measure bar heights by looking at the rightmost portion of the panel
        # (most recent bars)
        panel_w = mask.shape[1]
        recent_width = int(panel_w * 0.15)  # last ~15% of width
        recent_mask = mask[:, -recent_width:]

        # Find the maximum contiguous white pixels in each column
        bar_heights = []
        for col in range(recent_mask.shape[1]):
            col_data = recent_mask[:, col]
            bright = np.where(col_data > 128)[0]
            if len(bright) > 0:
                bar_heights.append(bright.max() - bright.min())

        if not bar_heights:
            logger.debug("No volume bars detected.")
            return {"volume": 0, "confidence": 0.0}

        # Take median of recent bar heights and map to a nominal volume scale
        median_height = float(np.median(bar_heights))
        panel_height = vol_bottom - vol_top
        ratio = median_height / panel_height
        nominal_volume = int(ratio * 1_000_000)  # scale to typical volume

        confidence = min(1.0, ratio * 5.0)  # heuristic confidence

        logger.debug("Parsed volume=%d (confidence=%.2f)", nominal_volume, confidence)
        return {"volume": nominal_volume, "confidence": round(confidence, 2)}
