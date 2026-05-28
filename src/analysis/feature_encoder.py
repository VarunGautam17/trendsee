"""Aggregate all analysis sub-module outputs into the canonical indicator JSON.

Output format matches the contract defined in architecture.md §2.2.
"""

from __future__ import annotations

from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.analysis.feature_encoder")


class FeatureEncoder:
    """Combine partial extractions into a single structured indicator snapshot."""

    def encode(
        self,
        timestamp: str,
        sequence_id: int,
        line_data: dict[str, Any],
        band_data: dict[str, Any],
        volume_data: dict[str, Any],
        patterns: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Produce the canonical feature vector.

        Args:
            timestamp: ISO-8601 UTC timestamp.
            sequence_id: monotonic capture sequence number.
            line_data: output from LineDetector.
            band_data: output from BandDetector.
            volume_data: output from VolumeParser.
            patterns: list of pattern dicts from PatternRecognizer.

        Returns:
            Structured dict ready for the Brain.
        """
        # Use the most recent line value as the current price proxy
        price = line_data.get("ema_9") or line_data.get("ema_21") or line_data.get("ema_50") or 0.0

        indicators = {
            "price": round(float(price), 2),
            "ema_9": line_data.get("ema_9"),
            "ema_21": line_data.get("ema_21"),
            "ema_50": line_data.get("ema_50"),
            "bb_upper": band_data.get("bb_upper"),
            "bb_lower": band_data.get("bb_lower"),
            "bb_middle": self._derive_bb_middle(band_data),
            "rsi_14": band_data.get("rsi_14"),
            "vwap": line_data.get("vwap"),
            "volume": volume_data.get("volume"),
            "patterns_detected": [p["pattern_id"] for p in patterns],
        }

        # Aggregate confidence
        confidences = [
            line_data.get("confidence", 0.0),
            band_data.get("confidence", 0.0),
            volume_data.get("confidence", 0.0),
        ]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        result = {
            "timestamp": timestamp,
            "sequence_id": sequence_id,
            "indicators": indicators,
            "extraction_confidence": round(avg_confidence, 2),
            "pattern_details": patterns,
        }

        logger.debug("Encoded feature vector for seq=%d (conf=%.2f)", sequence_id, avg_confidence)
        return result

    @staticmethod
    def _derive_bb_middle(band_data: dict[str, Any]) -> float | None:
        upper = band_data.get("bb_upper")
        lower = band_data.get("bb_lower")
        if upper is not None and lower is not None:
            return round((upper + lower) / 2.0, 2)
        return None
