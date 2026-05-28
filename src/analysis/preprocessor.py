"""Image preprocessing for the visual analysis pipeline.

Loads a chart screenshot and normalises it to a standard size and colour
space to ensure downstream modules receive consistent inputs.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np

from src.utils.logger import get_logger

logger = get_logger("trendsee.analysis.preprocessor")

_TARGET_SIZE = (800, 600)  # width, height


class Preprocessor:
    """Normalise a raw chart image for indicator extraction."""

    def process(self, image_path: str | Path) -> dict[str, Any]:
        """Load and preprocess the image.

        Returns a dict with:
            - ``original``: raw BGR image (numpy array)
            - ``resized``: resized to 800x600
            - ``rgb``: RGB conversion
            - ``hsv``: HSV conversion
            - ``gray``: 8-bit grayscale
            - ``edges``: Canny edge map
            - ``valid``: bool, False if image could not be loaded
        """
        image_path = Path(image_path)
        result: dict[str, Any] = {"valid": False, "path": str(image_path)}

        if not image_path.exists():
            logger.error("Image not found: %s", image_path)
            return result

        img = cv2.imread(str(image_path))
        if img is None:
            logger.error("OpenCV failed to read image: %s", image_path)
            return result

        result["valid"] = True
        result["original"] = img.copy()

        # Resize to standard working resolution
        resized = cv2.resize(img, _TARGET_SIZE, interpolation=cv2.INTER_AREA)
        result["resized"] = resized

        # Colour-space conversions
        result["rgb"] = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        result["hsv"] = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
        result["gray"] = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)

        # Edge enhancement (Canny)
        blurred = cv2.GaussianBlur(result["gray"], (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)
        result["edges"] = edges

        logger.debug("Preprocessed %s -> %s", image_path.name, _TARGET_SIZE)
        return result
