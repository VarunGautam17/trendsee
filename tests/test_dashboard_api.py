"""Phase 6 integration tests: Dashboard API."""

from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.dashboard.analytics_engine import AnalyticsEngine


def test_summary_has_expected_totals() -> None:
    engine = AnalyticsEngine()
    summary = engine.summary()
    assert summary["total_trades"] >= 200, f"Expected at least 200 trades, got {summary['total_trades']}"
    assert summary["wins"] + summary["losses"] >= 200
    assert "win_rate" in summary
    assert "net_pnl" in summary
    assert "max_drawdown_percent" in summary
    print(f"  Summary: {summary}")
    print("PASS: Summary totals correct.")


def test_trades_filtering() -> None:
    engine = AnalyticsEngine()
    all_trades = engine.trades(limit=200)
    assert len(all_trades) == 200

    # Filter by pattern
    bull = engine.trades(pattern="bull_flag", limit=200)
    assert len(bull) < 200, "Pattern filter should reduce results"
    for t in bull:
        assert "bull_flag" in (t.get("entry", {}).get("patterns", []))

    # Filter by confidence
    high_conf = engine.trades(min_confidence=0.8, limit=200)
    assert len(high_conf) < 200
    for t in high_conf:
        assert t.get("entry", {}).get("confidence", 0) >= 0.8

    print("PASS: Trade filtering works.")


def test_strategies_rankings() -> None:
    engine = AnalyticsEngine()
    rankings = engine.strategies()
    assert len(rankings) > 0
    # Check sorted by sharpe_like descending
    for i in range(len(rankings) - 1):
        assert rankings[i]["sharpe_like"] >= rankings[i + 1]["sharpe_like"]
    print(f"  Rankings: {rankings}")
    print("PASS: Strategy rankings sorted.")


def test_equity_curve_monotonic_length() -> None:
    engine = AnalyticsEngine()
    curve = engine.equity_curve()
    assert len(curve) >= 200, f"Expected at least 200 points, got {len(curve)}"
    # Equity should change over time
    equities = [p["equity"] for p in curve]
    assert equities[-1] != equities[0]
    print(f"  First equity: {equities[0]}, Last: {equities[-1]}")
    print("PASS: Equity curve length and variability.")


def test_patterns_data() -> None:
    engine = AnalyticsEngine()
    data = engine.patterns()
    assert "frequencies" in data
    assert "calendar" in data
    assert len(data["frequencies"]) > 0
    print(f"  Patterns tracked: {list(data['frequencies'].keys())}")
    print("PASS: Pattern data returned.")


if __name__ == "__main__":
    print("Running Phase 6 tests...\n")
    test_summary_has_expected_totals()
    print()
    test_trades_filtering()
    print()
    test_strategies_rankings()
    print()
    test_equity_curve_monotonic_length()
    print()
    test_patterns_data()
    print("\nAll Phase 6 tests passed.")
