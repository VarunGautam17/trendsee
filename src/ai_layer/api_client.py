"""Gemini API client wrapper.

Tries the official SDK first, falls back to a REST requests call.
Handles timeout (5 s), retry (2 retries), and rate-limit exceptions.

Expected return format::

    {
        "prediction": "LONG" | "SHORT" | "WAIT",
        "confidence": 0.0–1.0,
        "rationale": str,
        "source": "gemini_api",
    }
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from typing import Any

from src.utils.logger import get_logger

logger = get_logger("trendsee.ai.api")

_TIMEOUT = 5
_MAX_RETRIES = 2


class APIClient:
    """Wrap the Gemini API with timeout, retry, and structured parsing."""

    def __init__(self, api_key: str | None = None, model: str = "gemini-1.5-flash") -> None:
        self.api_key = api_key or os.getenv("AI_API_KEY", "")
        self.model = model
        self._sdk = None  # lazy-load

    def predict(self, prompt: str) -> dict[str, Any]:
        """Send *prompt* to Gemini and parse the response.

        Raises:
            RuntimeError: on persistent failure.
        """
        if not self.api_key:
            raise RuntimeError("AI_API_KEY not set")

        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                return self._call(prompt)
            except Exception as exc:
                last_exc = exc
                if self._is_rate_limit(exc):
                    sleep_backoff = 2 ** attempt
                    logger.warning("Rate-limited; backing off %.1fs (attempt %d/%d)", sleep_backoff, attempt + 1, _MAX_RETRIES + 1)
                    time.sleep(sleep_backoff)
                else:
                    logger.warning("API call failed (attempt %d/%d): %s", attempt + 1, _MAX_RETRIES + 1, exc)
                    if attempt < _MAX_RETRIES:
                        time.sleep(1.0)

        raise RuntimeError(f"Gemini API failed after {_MAX_RETRIES} retries: {last_exc}")

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _call(self, prompt: str) -> dict[str, Any]:
        """Try SDK first, then REST fallback."""
        try:
            return self._call_sdk(prompt)
        except ImportError:
            logger.debug("google-generativeai not installed; falling back to REST.")
            return self._call_rest(prompt)

    def _call_sdk(self, prompt: str) -> dict[str, Any]:
        import google.generativeai as genai

        genai.configure(api_key=self.api_key)
        model = genai.GenerativeModel(self.model)
        response = model.generate_content(prompt, request_options={"timeout": _TIMEOUT})
        raw_text = response.text
        return self._parse(raw_text)

    def _call_rest(self, prompt: str) -> dict[str, Any]:
        import requests

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 256},
        }
        resp = requests.post(url, json=payload, timeout=_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
        return self._parse(raw_text)

    @staticmethod
    def _parse(raw_text: str) -> dict[str, Any]:
        """Extract LONG/SHORT/WAIT and confidence from free-form text."""
        text = raw_text.upper()

        prediction = "WAIT"
        if "LONG" in text:
            prediction = "LONG"
        elif "SHORT" in text:
            prediction = "SHORT"

        # Extract any float 0–1 as confidence
        conf_match = re.search(r"(0\.\d+|1\.0|1)", text)
        confidence = float(conf_match.group(0)) if conf_match else 0.5
        confidence = max(0.0, min(1.0, confidence))

        return {
            "prediction": prediction,
            "confidence": round(confidence, 2),
            "rationale": raw_text.strip(),
            "source": "gemini_api",
        }

    @staticmethod
    def _is_rate_limit(exc: Exception) -> bool:
        msg = str(exc).lower()
        return "rate limit" in msg or "429" in msg or "quota" in msg
