"""Binance chart adapter — fetches real BTC/USDT klines and renders a trading chart.

Inherits rendering, indicator calculation, and metadata building from the
SyntheticGenerator so the output format is 100 % compatible with the analysis
pipeline.

Usage::

    from src.ingestion.binance_adapter import BinanceAdapter
    adapter = BinanceAdapter(symbol="BTCUSDT", interval="1m")
    img_path, meta = adapter.generate_chart(sequence_id=0)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import requests

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.ingestion.capture_adapter import SyntheticGenerator
from src.utils.logger import get_logger

logger = get_logger("trendsee.ingestion.binance")

_DEFAULT_BASE_URL = "https://api.binance.com/api/v3"


class BinanceAdapter(SyntheticGenerator):
    """Fetch real Binance klines and render a chart compatible with Trendsee."""

    def __init__(
        self,
        symbol: str = "BTCUSDT",
        interval: str = "1m",
        limit: int = 100,
        output_dir: str | Path = "data/binance_charts",
        base_url: str = _DEFAULT_BASE_URL,
    ) -> None:
        super().__init__(output_dir)
        self.symbol = symbol.upper()
        self.interval = interval
        self.limit = limit
        self.base_url = base_url

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def generate_chart(
        self,
        sequence_id: int = 0,
        n_candles: int | None = None,
        seed: int | None = None,
    ) -> tuple[Path, dict[str, Any]]:
        """Fetch live Binance data and render a chart + metadata.

        Returns the same tuple ``(image_path, metadata_dict)`` as
        ``SyntheticGenerator.generate_chart`` so downstream code needs no
        changes.
        """
        # 1. Fetch klines from Binance
        klines = self._fetch_klines(limit=n_candles or self.limit)
        df = self._klines_to_df(klines)

        # 2. Calculate indicators (inherited from SyntheticGenerator)
        df = self._calculate_indicators(df)

        # 3. Build metadata
        meta = self._build_metadata(df, sequence_id)
        meta["source"] = f"binance_{self.symbol}_{self.interval}"
        meta["symbol"] = self.symbol
        meta["interval"] = self.interval

        # 4. Render chart (inherited from SyntheticGenerator)
        img_path = self._render_chart(df, meta)
        meta_path = img_path.with_suffix(".json")
        meta["image_path"] = str(img_path.relative_to(self.output_dir.parent))
        meta["metadata_path"] = str(meta_path.relative_to(self.output_dir.parent))

        with open(meta_path, "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=2)

        logger.info(
            "Binance chart %s | %s %s | candles=%d → %s",
            sequence_id,
            self.symbol,
            self.interval,
            len(df),
            img_path.name,
        )
        return img_path, meta

    # ------------------------------------------------------------------
    # Binance API
    # ------------------------------------------------------------------

    def _fetch_klines(self, limit: int = 100) -> list[list[Any]]:
        """GET /klines from Binance public API."""
        url = f"{self.base_url}/klines"
        params = {
            "symbol": self.symbol,
            "interval": self.interval,
            "limit": limit,
        }
        try:
            response = requests.get(url, params=params, timeout=15)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, list) or len(data) == 0:
                raise ValueError("Empty or invalid klines response from Binance")
            return data
        except requests.RequestException as exc:
            logger.error("Binance API request failed: %s", exc)
            raise

    @staticmethod
    def _klines_to_df(klines: list[list[Any]]) -> pd.DataFrame:
        """Convert Binance kline array to the same DataFrame schema used by
        ``SyntheticGenerator``.

        Binance kline element format::

            [open_time, open, high, low, close, volume, close_time, ...]
        """
        opens = [float(k[1]) for k in klines]
        highs = [float(k[2]) for k in klines]
        lows = [float(k[3]) for k in klines]
        closes = [float(k[4]) for k in klines]
        volumes = [float(k[5]) for k in klines]

        df = pd.DataFrame(
            {
                "open": opens,
                "high": highs,
                "low": lows,
                "close": closes,
                "volume": volumes,
            }
        )
        return df
