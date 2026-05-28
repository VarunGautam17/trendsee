"""FastAPI routes for the Trendsee dashboard.

Endpoints:
    GET /api/trades
    GET /api/summary
    GET /api/strategies
    GET /api/equity
    GET /api/patterns
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from fastapi import APIRouter, Query

from src.dashboard.analytics_engine import AnalyticsEngine

router = APIRouter(prefix="/api")
engine = AnalyticsEngine()


@router.get("/trades")
def get_trades(
    start_date: str | None = Query(None, description="ISO date filter (YYYY-MM-DD)"),
    end_date: str | None = Query(None, description="ISO date filter (YYYY-MM-DD)"),
    pattern: str | None = Query(None, description="Pattern name filter"),
    min_confidence: float | None = Query(None, ge=0.0, le=1.0, description="Minimum entry confidence"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> dict[str, Any]:
    """List closed trades with optional filters."""
    trades = engine.trades(
        start_date=start_date,
        end_date=end_date,
        pattern=pattern,
        min_confidence=min_confidence,
        limit=limit,
        offset=offset,
    )
    return {"trades": trades, "count": len(trades)}


@router.get("/summary")
def get_summary() -> dict[str, Any]:
    return engine.summary()


@router.get("/strategies")
def get_strategies() -> dict[str, Any]:
    return {"strategies": engine.strategies()}


@router.get("/equity")
def get_equity() -> dict[str, Any]:
    return {"curve": engine.equity_curve()}


@router.get("/patterns")
def get_patterns() -> dict[str, Any]:
    """Pattern frequency heatmap and calendar data."""
    return engine.patterns()
