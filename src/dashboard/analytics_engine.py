"""Analytics engine: pre-computes summaries from trade data.

Reads from ``data/trades/decisions.jsonl`` and ``data/trades/outcomes.jsonl``,
refreshing every 60 seconds on demand.
"""

from __future__ import annotations

import json
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from src.feedback.decision_log import DecisionLog
from src.feedback.outcome_log import OutcomeLog
from src.feedback.pattern_db import PatternDB
from src.feedback.confidence_scorer import ConfidenceScorer
from src.utils.logger import get_logger

logger = get_logger("trendsee.dashboard.analytics")

_REFRESH_INTERVAL = 60.0


class AnalyticsEngine:
    """Pre-computed analytics refreshed from disk on demand."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last_refresh = 0.0
        self._cache: dict[str, Any] = {}
        self._decision_log = DecisionLog()
        self._outcome_log = OutcomeLog()
        self._pattern_db = PatternDB()
        self._confidence = ConfidenceScorer()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def summary(self) -> dict[str, Any]:
        """Aggregate metrics: total trades, win rate, net PnL, max drawdown."""
        self._refresh_if_stale()
        with self._lock:
            return dict(self._cache.get("summary", self._compute_summary()))

    def trades(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
        pattern: str | None = None,
        min_confidence: float | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """List trades with optional filters."""
        all_outcomes = self._outcome_log.read_all()
        filtered = []

        for rec in all_outcomes:
            ts = rec.get("exit", {}).get("timestamp", "")
            if start_date and ts < start_date:
                continue
            if end_date and ts > end_date:
                continue

            entry = rec.get("entry", {})
            patterns = entry.get("patterns", [])
            if pattern and pattern not in patterns:
                continue

            conf = entry.get("confidence", 0.0)
            if min_confidence is not None and conf < min_confidence:
                continue

            filtered.append(rec)

        return filtered[offset:offset + limit]

    def strategies(self) -> list[dict[str, Any]]:
        outcomes = self._outcome_log.read_all()
        stats: dict[str, dict[str, Any]] = defaultdict(
            lambda: {"wins": 0, "losses": 0, "total_pnl": 0.0, "pnls": []}
        )

        for rec in outcomes:
            sid = rec.get("strategy_id", "unknown")
            result = rec.get("result", "neutral")
            pnl = rec.get("pnl", 0.0)
            stats[sid]["total_pnl"] += pnl
            stats[sid]["pnls"].append(pnl)
            if result == "win":
                stats[sid]["wins"] += 1
            elif result == "loss":
                stats[sid]["losses"] += 1

        rankings = []
        for sid, s in stats.items():
            total = s["wins"] + s["losses"]
            win_rate = s["wins"] / total if total > 0 else 0.0
            pnls = s["pnls"]
            avg_pnl = sum(pnls) / len(pnls) if pnls else 0.0
            std = (sum((p - avg_pnl) ** 2 for p in pnls) / len(pnls)) ** 0.5 if pnls else 0.0
            sharpe_like = avg_pnl / std if std > 0 else 0.0
            current_conf = self._confidence.get(sid).get("confidence", 0.5)
            rankings.append({
                "strategy_id": sid,
                "total_trades": total,
                "win_rate": round(win_rate, 4),
                "total_pnl": round(s["total_pnl"], 2),
                "avg_pnl": round(avg_pnl, 2),
                "sharpe_like": round(sharpe_like, 4),
                "current_confidence": round(current_conf, 4),
            })

        rankings.sort(key=lambda x: x["sharpe_like"], reverse=True)
        return rankings

    def equity_curve(self) -> list[dict[str, Any]]:
        """Equity curve time-series from outcome log."""
        outcomes = self._outcome_log.read_all()
        # Sort by timestamp
        outcomes = sorted(outcomes, key=lambda r: r.get("exit", {}).get("timestamp", ""))
        equity = 100_000.0  # starting baseline
        curve = []
        for rec in outcomes:
            pnl = rec.get("pnl", 0.0)
            equity += pnl
            curve.append({
                "timestamp": rec.get("exit", {}).get("timestamp", ""),
                "trade_id": rec.get("trade_id"),
                "equity": round(equity, 2),
                "pnl": round(pnl, 2),
            })
        return curve

    def patterns(self) -> dict[str, Any]:
        """Pattern detection frequency heatmap."""
        all_patterns = self._pattern_db.all_patterns()
        frequencies = {
            pid: {
                "win_count": data["win_count"],
                "loss_count": data["loss_count"],
                "avg_pnl": data["avg_pnl"],
                "win_rate": data["win_count"] / (data["win_count"] + data["loss_count"])
                if (data["win_count"] + data["loss_count"]) > 0 else 0.0,
            }
            for pid, data in all_patterns.items()
        }
        # Calendar-style grouping by date
        outcomes = self._outcome_log.read_all()
        calendar: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for rec in outcomes:
            ts = rec.get("exit", {}).get("timestamp", "")
            if ts:
                day = ts[:10]  # YYYY-MM-DD
                for pat in rec.get("entry", {}).get("patterns", []):
                    calendar[day][pat] += 1

        return {
            "frequencies": frequencies,
            "calendar": dict(calendar),
        }

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _refresh_if_stale(self) -> None:
        now = time.time()
        with self._lock:
            if now - self._last_refresh < _REFRESH_INTERVAL:
                return
            self._cache["summary"] = self._compute_summary()
            self._last_refresh = now

    def _compute_summary(self) -> dict[str, Any]:
        outcomes = self._outcome_log.read_all()
        total = len(outcomes)
        wins = sum(1 for r in outcomes if r.get("result") == "win")
        losses = sum(1 for r in outcomes if r.get("result") == "loss")
        net_pnl = sum(r.get("pnl", 0.0) for r in outcomes)

        # Max drawdown from equity curve
        equity = 100_000.0
        peak = equity
        max_dd = 0.0
        for rec in sorted(outcomes, key=lambda r: r.get("exit", {}).get("timestamp", "")):
            equity += rec.get("pnl", 0.0)
            if equity > peak:
                peak = equity
            dd = (peak - equity) / peak * 100 if peak > 0 else 0.0
            if dd > max_dd:
                max_dd = dd

        return {
            "total_trades": total,
            "wins": wins,
            "losses": losses,
            "win_rate": round(wins / total, 4) if total > 0 else 0.0,
            "net_pnl": round(net_pnl, 2),
            "max_drawdown_percent": round(max_dd, 2),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
