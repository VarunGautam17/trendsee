"""Synthetic chart generator for simulated screen capture.

Generates realistic OHLC candlestick charts with overlaid technical
indicators (EMA, BB, VWAP, volume, RSI) and saves both the PNG image
and a JSON metadata file for validation / fallback.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # headless-safe backend
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle
from matplotlib.gridspec import GridSpec

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.utils.logger import get_logger

logger = get_logger("trendsee.ingestion")

# ---------------------------------------------------------------------------
# Colour palette – bright / distinct for reliable CV detection later
# ---------------------------------------------------------------------------

_COLORS = {
    "candle_up": "#2ECC71",
    "candle_down": "#E74C3C",
    "ema_9": "#FF6B35",
    "ema_21": "#4ECDC4",
    "ema_50": "#9B59B6",
    "vwap": "#F1C40F",
    "bb_upper": "#E74C3C",
    "bb_lower": "#2ECC71",
    "bb_middle": "#95A5A6",
    "volume": "#3498DB",
    "rsi": "#E67E22",
    "grid": "#34495E",
    "bg": "#1A1A2E",
    "text": "#ECF0F1",
}

_FIG_SIZE = (12, 9)  # inches -> 1200x900 px at 100 dpi
_DPI = 100


# ---------------------------------------------------------------------------
# Generator
# ---------------------------------------------------------------------------

class SyntheticGenerator:
    """Generate synthetic trading charts with known indicator metadata."""

    def __init__(self, output_dir: str | Path = "data/synthetic_charts") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_chart(
        self,
        sequence_id: int,
        n_candles: int = 60,
        seed: int | None = None,
    ) -> tuple[Path, dict[str, Any]]:
        """Generate one chart image + metadata.

        Returns:
            (image_path, metadata_dict)
        """
        if seed is not None:
            np.random.seed(seed)

        df = self._generate_prices(n_candles)
        df = self._calculate_indicators(df)
        meta = self._build_metadata(df, sequence_id)

        img_path = self._render_chart(df, meta)
        meta_path = img_path.with_suffix(".json")
        meta["image_path"] = str(img_path.relative_to(self.output_dir.parent))
        meta["metadata_path"] = str(meta_path.relative_to(self.output_dir.parent))

        with open(meta_path, "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=2)

        logger.debug("Generated chart %s -> %s", sequence_id, img_path.name)
        return img_path, meta

    # ------------------------------------------------------------------
    # Data generation
    # ------------------------------------------------------------------

    @staticmethod
    def _generate_prices(n: int = 60) -> pd.DataFrame:
        """Generate random-walk OHLC data with realistic intrabar wicks."""
        # Random walk for close prices
        returns = np.random.normal(0.0005, 0.015, n)
        start_price = np.random.uniform(80.0, 200.0)
        closes = start_price * np.exp(np.cumsum(returns))
        closes = np.maximum(closes, 0.01)  # clamp > 0

        # Generate OHLC from close with realistic wicks
        opens = np.zeros(n)
        highs = np.zeros(n)
        lows = np.zeros(n)

        opens[0] = closes[0] * (1 + np.random.normal(0, 0.005))
        for i in range(1, n):
            opens[i] = closes[i - 1] * (1 + np.random.normal(0, 0.003))

        for i in range(n):
            body = abs(closes[i] - opens[i])
            wick = body * np.random.uniform(0.5, 2.0)
            highs[i] = max(opens[i], closes[i]) + wick
            lows[i] = min(opens[i], closes[i]) - wick
            # Ensure low > 0
            lows[i] = max(lows[i], 0.01)

        volume = np.random.lognormal(12, 0.8, n).astype(int)

        df = pd.DataFrame(
            {
                "open": opens.astype(float),
                "high": highs.astype(float),
                "low": lows.astype(float),
                "close": closes.astype(float),
                "volume": volume,
            }
        )
        return df

    @staticmethod
    def _calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
        """Add EMA, BB, VWAP, RSI columns."""
        df = df.copy()

        # EMAs
        df["ema_9"] = df["close"].ewm(span=9, adjust=False).mean()
        df["ema_21"] = df["close"].ewm(span=21, adjust=False).mean()
        df["ema_50"] = df["close"].ewm(span=50, adjust=False).mean()

        # Bollinger Bands (20, 2)
        sma_20 = df["close"].rolling(window=20, min_periods=1).mean()
        std_20 = df["close"].rolling(window=20, min_periods=1).std().fillna(0)
        df["bb_middle"] = sma_20
        df["bb_upper"] = sma_20 + 2 * std_20
        df["bb_lower"] = sma_20 - 2 * std_20

        # VWAP (cumulative)
        tp = (df["high"] + df["low"] + df["close"]) / 3.0
        cum_tp_vol = (tp * df["volume"]).cumsum()
        cum_vol = df["volume"].cumsum()
        df["vwap"] = cum_tp_vol / cum_vol.replace(0, np.nan)
        df["vwap"] = df["vwap"].fillna(df["close"])

        # RSI 14
        delta = df["close"].diff()
        gain = delta.where(delta > 0, 0.0)
        loss = (-delta).where(delta < 0, 0.0)
        avg_gain = gain.ewm(alpha=1 / 14, min_periods=1, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1 / 14, min_periods=1, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        df["rsi_14"] = 100 - (100 / (1 + rs))
        df["rsi_14"] = df["rsi_14"].fillna(50.0).clip(0, 100)

        return df

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------

    def _build_metadata(self, df: pd.DataFrame, sequence_id: int) -> dict[str, Any]:
        """Produce the canonical indicator JSON (ground truth)."""
        last = df.iloc[-1]
        return {
            "timestamp": pd.Timestamp.utcnow().isoformat(),
            "sequence_id": sequence_id,
            "source": "synthetic_generator_v1",
            "indicators": {
                "price": round(float(last["close"]), 2),
                "ema_9": round(float(last["ema_9"]), 2),
                "ema_21": round(float(last["ema_21"]), 2),
                "ema_50": round(float(last["ema_50"]), 2),
                "bb_upper": round(float(last["bb_upper"]), 2),
                "bb_lower": round(float(last["bb_lower"]), 2),
                "bb_middle": round(float(last["bb_middle"]), 2),
                "rsi_14": round(float(last["rsi_14"]), 2),
                "vwap": round(float(last["vwap"]), 2),
                "volume": int(last["volume"]),
                "patterns_detected": self._detect_patterns(df),
            },
            "extraction_confidence": 1.0,  # ground truth
            "chart_geometry": {
                "fig_size": _FIG_SIZE,
                "dpi": _DPI,
                "n_candles": len(df),
            },
            "price_series": {
                "open": df["open"].tolist(),
                "high": df["high"].tolist(),
                "low": df["low"].tolist(),
                "close": df["close"].tolist(),
                "volume": df["volume"].tolist(),
                "ema_9": df["ema_9"].tolist(),
                "ema_21": df["ema_21"].tolist(),
                "ema_50": df["ema_50"].tolist(),
                "vwap": df["vwap"].tolist(),
                "bb_upper": df["bb_upper"].tolist(),
                "bb_lower": df["bb_lower"].tolist(),
                "rsi_14": df["rsi_14"].tolist(),
            },
        }

    @staticmethod
    def _detect_patterns(df: pd.DataFrame) -> list[str]:
        """Rule-based pattern detection on the full series."""
        patterns: list[str] = []
        c = df["close"].values
        e9 = df["ema_9"].values
        e21 = df["ema_21"].values

        n = len(c)
        if n < 10:
            return patterns

        # EMA cross up
        if e9[-2] <= e21[-2] and e9[-1] > e21[-1]:
            patterns.append("ema_cross_up")
        # EMA cross down
        elif e9[-2] >= e21[-2] and e9[-1] < e21[-1]:
            patterns.append("ema_cross_down")

        # Simple flag detection (last 10 candles)
        w = c[-10:]
        trend = np.polyfit(np.arange(len(w)), w, 1)[0]
        if trend > 0.02 * np.mean(w):
            patterns.append("bull_flag")
        elif trend < -0.02 * np.mean(w):
            patterns.append("bear_flag")

        # Double top / bottom (local extrema in last 20)
        w20 = c[-20:]
        if len(w20) >= 5:
            peak_idx = np.argmax(w20)
            trough_idx = np.argmin(w20)
            # Check for two peaks near same level
            sorted_peaks = np.argsort(w20)[-3:]
            if len(sorted_peaks) >= 2:
                p1, p2 = w20[sorted_peaks[0]], w20[sorted_peaks[1]]
                if abs(p1 - p2) / np.mean([p1, p2]) < 0.02:
                    patterns.append("double_top")
            # Check for two troughs near same level
            sorted_troughs = np.argsort(w20)[:3]
            if len(sorted_troughs) >= 2:
                t1, t2 = w20[sorted_troughs[0]], w20[sorted_troughs[1]]
                if abs(t1 - t2) / np.mean([t1, t2]) < 0.02:
                    patterns.append("double_bottom")

        return patterns

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def _render_chart(self, df: pd.DataFrame, meta: dict[str, Any]) -> Path:
        fig = plt.figure(figsize=_FIG_SIZE, dpi=_DPI, facecolor=_COLORS["bg"])
        gs = GridSpec(3, 1, height_ratios=[3, 1, 1], hspace=0.05)

        ax_main = fig.add_subplot(gs[0])
        ax_vol = fig.add_subplot(gs[1], sharex=ax_main)
        ax_rsi = fig.add_subplot(gs[2], sharex=ax_main)

        for ax in (ax_main, ax_vol, ax_rsi):
            ax.set_facecolor(_COLORS["bg"])
            ax.tick_params(colors=_COLORS["text"])
            ax.xaxis.label.set_color(_COLORS["text"])
            ax.yaxis.label.set_color(_COLORS["text"])
            for spine in ax.spines.values():
                spine.set_color(_COLORS["grid"])

        # --- Main panel: candlesticks ---
        x = np.arange(len(df))
        for i, row in df.iterrows():
            idx = int(i)
            color = _COLORS["candle_up"] if row["close"] >= row["open"] else _COLORS["candle_down"]
            body_bottom = min(row["open"], row["close"])
            body_height = abs(row["close"] - row["open"])
            if body_height == 0:
                body_height = 0.01  # minimum visible body
            ax_main.add_patch(
                Rectangle(
                    (idx - 0.35, body_bottom),
                    0.7,
                    body_height,
                    facecolor=color,
                    edgecolor=color,
                    linewidth=0.5,
                )
            )
            # wicks
            ax_main.plot([idx, idx], [row["low"], row["high"]], color=color, linewidth=0.5)

        ax_main.plot(x, df["ema_9"], color=_COLORS["ema_9"], linewidth=1.2, label="EMA9")
        ax_main.plot(x, df["ema_21"], color=_COLORS["ema_21"], linewidth=1.2, label="EMA21")
        ax_main.plot(x, df["ema_50"], color=_COLORS["ema_50"], linewidth=1.2, label="EMA50")
        ax_main.plot(x, df["vwap"], color=_COLORS["vwap"], linewidth=1.0, linestyle="--", label="VWAP")
        ax_main.plot(x, df["bb_upper"], color=_COLORS["bb_upper"], linewidth=0.8, linestyle="-.", label="BB+")
        ax_main.plot(x, df["bb_lower"], color=_COLORS["bb_lower"], linewidth=0.8, linestyle="-.", label="BB-")
        ax_main.plot(x, df["bb_middle"], color=_COLORS["bb_middle"], linewidth=0.6, label="BB mid")

        ax_main.legend(loc="upper left", fontsize=7, facecolor=_COLORS["bg"], edgecolor=_COLORS["grid"], labelcolor=_COLORS["text"])
        ax_main.set_ylabel("Price", color=_COLORS["text"])
        ax_main.grid(True, alpha=0.15, color=_COLORS["grid"])

        # --- Volume panel ---
        colors_vol = [
            _COLORS["candle_up"] if c >= o else _COLORS["candle_down"]
            for c, o in zip(df["close"], df["open"])
        ]
        ax_vol.bar(x, df["volume"], color=colors_vol, width=0.7, alpha=0.8)
        ax_vol.set_ylabel("Vol", color=_COLORS["text"])
        ax_vol.grid(True, alpha=0.15, color=_COLORS["grid"])

        # --- RSI panel ---
        ax_rsi.plot(x, df["rsi_14"], color=_COLORS["rsi"], linewidth=1.2)
        ax_rsi.axhline(70, color="red", linewidth=0.5, linestyle="--", alpha=0.5)
        ax_rsi.axhline(30, color="green", linewidth=0.5, linestyle="--", alpha=0.5)
        ax_rsi.axhline(50, color="gray", linewidth=0.5, linestyle=":", alpha=0.3)
        ax_rsi.set_ylim(0, 100)
        ax_rsi.set_ylabel("RSI", color=_COLORS["text"])
        ax_rsi.grid(True, alpha=0.15, color=_COLORS["grid"])

        img_path = self.output_dir / f"chart_{meta['sequence_id']:06d}.png"
        fig.savefig(img_path, dpi=_DPI, facecolor=_COLORS["bg"], edgecolor="none")
        plt.close(fig)

        return img_path
