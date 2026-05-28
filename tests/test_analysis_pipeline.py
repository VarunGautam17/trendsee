"""Integration test: Phase 1 verification.

Generate 10 synthetic charts and assert that the analysis pipeline
produces the canonical indicator JSON with all required keys.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.analysis.pipeline import AnalysisPipeline
from src.ingestion.capture_adapter import SyntheticGenerator

# Canonical keys expected in the final indicator JSON
_REQUIRED_INDICATOR_KEYS = {
    "price",
    "ema_9",
    "ema_21",
    "ema_50",
    "bb_upper",
    "bb_lower",
    "bb_middle",
    "rsi_14",
    "vwap",
    "volume",
    "patterns_detected",
}

_REQUIRED_TOP_KEYS = {
    "timestamp",
    "sequence_id",
    "indicators",
    "extraction_confidence",
    "pattern_details",
}


def test_pipeline_produces_all_keys() -> None:
    """Phase 1 verification: 10 charts → pipeline → all keys present."""
    generator = SyntheticGenerator()
    pipeline = AnalysisPipeline()

    for seq in range(10):
        img_path, meta = generator.generate_chart(sequence_id=seq, seed=42 + seq)

        assert img_path.exists(), f"Image not created for seq={seq}"
        assert meta is not None, f"Metadata missing for seq={seq}"

        result = pipeline.run(img_path, meta)

        # Top-level keys
        missing_top = _REQUIRED_TOP_KEYS - set(result.keys())
        assert not missing_top, f"Seq {seq}: missing top-level keys: {missing_top}"

        # Indicator keys
        indicators = result.get("indicators", {})
        missing_ind = _REQUIRED_INDICATOR_KEYS - set(indicators.keys())
        assert not missing_ind, f"Seq {seq}: missing indicator keys: {missing_ind}"

        # Pattern details is a list
        assert isinstance(result.get("pattern_details"), list)
        assert isinstance(indicators.get("patterns_detected"), list)

        # Extraction confidence is a number
        assert isinstance(result.get("extraction_confidence"), (int, float))

        print(f"  seq={seq}  price={indicators['price']}  patterns={indicators['patterns_detected']}  conf={result['extraction_confidence']:.2f}")

    print("\nPASS: All 10 charts produced complete indicator JSON.")


def test_metadata_matches_image() -> None:
    """Verify that metadata file is written alongside the image."""
    generator = SyntheticGenerator()
    img_path, meta = generator.generate_chart(sequence_id=999, seed=1)

    meta_path = img_path.with_suffix(".json")
    assert meta_path.exists(), "Metadata JSON not written alongside image"

    with open(meta_path, "r", encoding="utf-8") as fh:
        loaded = json.load(fh)
    assert loaded["sequence_id"] == 999
    assert "indicators" in loaded
    print("PASS: Metadata file round-trips correctly.")


if __name__ == "__main__":
    print("Running Phase 1 integration tests...\n")
    test_pipeline_produces_all_keys()
    test_metadata_matches_image()
    print("\nAll Phase 1 tests passed.")
