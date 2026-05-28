"""AI Prediction Layer package.

Orchestrates the flow:
    Cache -> API Client -> Fallback Engine
"""

from __future__ import annotations

import os
from typing import Any

from src.ai_layer.api_client import APIClient
from src.ai_layer.fallback_engine import FallbackEngine
from src.ai_layer.prediction_cache import PredictionCache
from src.ai_layer.prompt_builder import PromptBuilder
from src.utils.logger import get_logger

logger = get_logger("trendsee.ai")


class AILayer:
    """High-level facade for AI predictions.

    Usage::

        ai = AILayer(api_key="...", use_api=True)
        prediction = ai.predict(snapshot)
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gemini-1.5-flash",
        use_api: bool = True,
        cache_ttl: float = 60.0,
    ) -> None:
        self.use_api = use_api
        self.prompt_builder = PromptBuilder()
        self.cache = PredictionCache(ttl=cache_ttl)
        self.fallback = FallbackEngine()

        if use_api:
            key = api_key or os.getenv("AI_API_KEY")
            if key:
                self.client = APIClient(api_key=key, model=model)
            else:
                logger.warning("AI_API_KEY not set; falling back to deterministic engine.")
                self.client = None
                self.use_api = False
        else:
            self.client = None

    def predict(self, snapshot: dict[str, Any]) -> dict[str, Any]:
        """Get a prediction for *snapshot*, using cache or API/fallback."""
        # 1. Check cache
        cached = self.cache.get(snapshot)
        if cached is not None:
            logger.debug("AI prediction served from cache.")
            return cached

        # 2. Try API if enabled
        if self.use_api and self.client is not None:
            try:
                prompt = self.prompt_builder.build(snapshot)
                result = self.client.predict(prompt)
                self.cache.set(snapshot, result)
                logger.debug("AI prediction from API: %s (conf=%.2f)", result["prediction"], result["confidence"])
                return result
            except Exception as exc:
                logger.warning("API prediction failed: %s; using fallback.", exc)

        # 3. Fallback engine
        result = self.fallback.predict(snapshot)
        self.cache.set(snapshot, result)
        logger.debug("AI prediction from fallback: %s (conf=%.2f)", result["prediction"], result["confidence"])
        return result
