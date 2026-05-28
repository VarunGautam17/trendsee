"""Phase 3 integration tests for the AI Prediction Layer."""

from __future__ import annotations

import sys
import time
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.ai_layer import AILayer
from src.ai_layer.fallback_engine import FallbackEngine
from src.ai_layer.prediction_cache import PredictionCache
from src.ai_layer.prompt_builder import PromptBuilder


def _make_snapshot(
    price: float = 150.0,
    ema_9: float = 149.5,
    ema_21: float = 148.0,
    rsi: float = 55.0,
    vwap: float = 148.5,
    patterns: list[str] | None = None,
) -> dict:
    return {
        "indicators": {
            "price": price,
            "ema_9": ema_9,
            "ema_21": ema_21,
            "ema_50": 145.0,
            "bb_upper": 155.0,
            "bb_lower": 140.0,
            "rsi_14": rsi,
            "vwap": vwap,
            "volume": 500000,
            "patterns_detected": patterns or ["bull_flag"],
        }
    }


def test_prompt_builder_format() -> None:
    pb = PromptBuilder()
    snap = _make_snapshot()
    prompt = pb.build(snap)
    assert "Price 150.00" in prompt
    assert "EMA9" in prompt
    assert "RSI" in prompt
    assert "Predict LONG, SHORT, or WAIT" in prompt
    print(f"  Prompt: {prompt[:100]}...")
    print("PASS: Prompt builder format.")


def test_fallback_engine_bullish() -> None:
    engine = FallbackEngine()
    snap = _make_snapshot(ema_9=152.0, ema_21=148.0, rsi=45.0, vwap=148.0)
    result = engine.predict(snap)
    assert result["prediction"] == "LONG", f"Expected LONG, got {result['prediction']}"
    assert 0.0 <= result["confidence"] <= 1.0
    assert result["source"] == "fallback_engine"
    assert "rationale" in result
    print(f"  Fallback bullish: {result}")
    print("PASS: Fallback engine bullish.")


def test_fallback_engine_bearish() -> None:
    engine = FallbackEngine()
    snap = _make_snapshot(ema_9=145.0, ema_21=148.0, rsi=75.0, vwap=152.0)
    result = engine.predict(snap)
    assert result["prediction"] == "SHORT", f"Expected SHORT, got {result['prediction']}"
    assert 0.0 <= result["confidence"] <= 1.0
    print(f"  Fallback bearish: {result}")
    print("PASS: Fallback engine bearish.")


def test_prediction_cache_hit_and_expiry() -> None:
    cache = PredictionCache(capacity=4, ttl=0.5)
    snap = _make_snapshot()

    # Miss
    assert cache.get(snap) is None

    # Set
    cache.set(snap, {"prediction": "LONG", "confidence": 0.8})
    assert cache.get(snap) is not None
    assert cache.get(snap)["prediction"] == "LONG"

    # Wait for expiry
    time.sleep(0.6)
    assert cache.get(snap) is None, "Cache entry should have expired"

    print("PASS: Cache hit and expiry.")


def test_cache_reduces_api_calls() -> None:
    """Stable indicators should hit cache; different ones should miss."""
    cache = PredictionCache(capacity=4, ttl=60.0)
    snap1 = _make_snapshot(price=150.0, ema_9=149.5)
    snap2 = _make_snapshot(price=150.0, ema_9=149.5)  # identical
    snap3 = _make_snapshot(price=160.0, ema_9=159.0)  # different

    cache.set(snap1, {"prediction": "LONG", "confidence": 0.7})
    assert cache.get(snap2) is not None, "Identical snapshot should be cached"
    assert cache.get(snap3) is None, "Different snapshot should miss"

    print("PASS: Cache deduplication.")


def test_ai_layer_offline_mode() -> None:
    """AILayer with use_api=False should always return fallback prediction."""
    ai = AILayer(use_api=False)
    snap = _make_snapshot()
    result = ai.predict(snap)
    assert result["source"] == "fallback_engine"
    assert result["prediction"] in ("LONG", "SHORT", "WAIT")
    assert 0.0 <= result["confidence"] <= 1.0
    print(f"  Offline prediction: {result}")
    print("PASS: AI layer offline mode.")


def test_ai_layer_20_ticks_fallback() -> None:
    """Phase 3 verification: 20 ticks offline, no exceptions."""
    import random
    ai = AILayer(use_api=False)
    random.seed(7)

    for i in range(20):
        snap = _make_snapshot(
            price=random.uniform(80.0, 200.0),
            ema_9=random.uniform(80.0, 200.0),
            ema_21=random.uniform(80.0, 200.0),
            rsi=random.uniform(20.0, 80.0),
            vwap=random.uniform(80.0, 200.0),
            patterns=random.choice([
                ["bull_flag"],
                ["bear_flag"],
                ["ema_cross_up"],
                ["ema_cross_down"],
                [],
            ]),
        )
        result = ai.predict(snap)
        assert result["prediction"] in ("LONG", "SHORT", "WAIT")
        assert 0.0 <= result["confidence"] <= 1.0

    print("PASS: 20 ticks offline without exceptions.")


def test_ai_layer_caches_predictions() -> None:
    """Same snapshot twice should hit cache and have fallback source."""
    ai = AILayer(use_api=False)
    snap = _make_snapshot(price=150.0, ema_9=149.5)

    r1 = ai.predict(snap)
    r2 = ai.predict(snap)
    assert r1 == r2
    assert len(ai.cache) == 1
    print("PASS: AI layer caching.")


if __name__ == "__main__":
    print("Running Phase 3 tests...\n")
    test_prompt_builder_format()
    print()
    test_fallback_engine_bullish()
    print()
    test_fallback_engine_bearish()
    print()
    test_prediction_cache_hit_and_expiry()
    print()
    test_cache_reduces_api_calls()
    print()
    test_ai_layer_offline_mode()
    print()
    test_ai_layer_20_ticks_fallback()
    print()
    test_ai_layer_caches_predictions()
    print("\nAll Phase 3 tests passed.")
