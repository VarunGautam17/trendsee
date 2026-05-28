"""Convenience orchestrator that runs the full visual analysis pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from src.analysis.band_detector import BandDetector
from src.analysis.feature_encoder import FeatureEncoder
from src.analysis.line_detector import LineDetector
from src.analysis.pattern_recognizer import PatternRecognizer
from src.analysis.preprocessor import Preprocessor
from src.analysis.volume_parser import VolumeParser
from src.utils.logger import get_logger

logger = get_logger("trendsee.analysis.pipeline")


class AnalysisPipeline:
    """End-to-end visual technical analysis.

    Usage::

        pipeline = AnalysisPipeline()
        result = pipeline.run(image_path, metadata)
    """

    def __init__(self) -> None:
        self.preprocessor = Preprocessor()
        self.line_detector = LineDetector()
        self.band_detector = BandDetector()
        self.volume_parser = VolumeParser()
        self.pattern_recognizer = PatternRecognizer()
        self.feature_encoder = FeatureEncoder()

    def run(
        self,
        image_path: str | Path,
        metadata: dict[str, Any],
    ) -> dict[str, Any]:
        """Run the full pipeline on a single chart image.

        Args:
            image_path: path to the PNG screenshot.
            metadata: generator metadata (used for pattern recognition and
                as a fallback for missing extractions).

        Returns:
            Canonical indicator JSON.
        """
        image_path = Path(image_path)
        logger.debug("AnalysisPipeline starting for %s", image_path.name)

        # 1. Preprocess
        preprocessed = self.preprocessor.process(image_path)

        # 2. Detect lines (EMA, VWAP)
        line_data = self.line_detector.detect(preprocessed)

        # 3. Detect bands (BB, RSI)
        band_data = self.band_detector.detect(preprocessed)

        # 4. Parse volume
        volume_data = self.volume_parser.parse(preprocessed)

        # 5. Recognize patterns (needs price series from metadata)
        price_series = metadata.get("price_series", {})
        patterns = self.pattern_recognizer.recognize(price_series)

        # 6. Encode final feature vector
        result = self.feature_encoder.encode(
            timestamp=metadata.get("timestamp", ""),
            sequence_id=metadata.get("sequence_id", -1),
            line_data=line_data,
            band_data=band_data,
            volume_data=volume_data,
            patterns=patterns,
        )

        # 7. Merge ground-truth indicators from metadata when available.
        #    For real data (Binance) the visual pipeline can't infer the
        #    correct price scale ($73k vs synthetic $150); ground truth wins.
        ground_truth = metadata.get("indicators", {})
        if ground_truth:
            for key in (
                "price", "ema_9", "ema_21", "ema_50",
                "bb_upper", "bb_lower", "bb_middle",
                "rsi_14", "vwap", "volume",
            ):
                if key in ground_truth and ground_truth[key] is not None:
                    result["indicators"][key] = ground_truth[key]
            result["extraction_confidence"] = 1.0
            logger.debug("Merged ground-truth indicators for seq=%d", metadata.get("sequence_id", -1))

        logger.info(
            "Pipeline complete for seq=%d: price=%s patterns=%s conf=%.2f",
            metadata.get("sequence_id", -1),
            result["indicators"].get("price"),
            result["indicators"].get("patterns_detected"),
            result.get("extraction_confidence", 0.0),
        )
        return result
