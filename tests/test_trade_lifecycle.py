"""Integration test: Phase 2 verification.

End-to-end trade lifecycle:
1. Inject indicator snapshot -> Brain fires signal
2. Simulate price hitting TP -> position closes with positive PnL
3. Assert all trade fields populated (pnl, pnl_percent, result)
4. Run 50 randomized ticks without exceptions
"""

from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.brain import Brain, ContextStore
from src.utils.logger import get_logger

logger = get_logger("trendsee.tests")


def _make_snapshot(
    price: float = 150.0,
    ema_9: float = 149.0,
    ema_21: float = 148.0,
    ema_50: float = 145.0,
    vwap: float = 148.5,
    bb_upper: float = 155.0,
    bb_lower: float = 140.0,
    rsi: float = 55.0,
    volume: int = 500000,
    patterns: list[str] | None = None,
) -> dict:
    return {
        "timestamp": "2026-05-28T10:00:00Z",
        "sequence_id": 1,
        "indicators": {
            "price": price,
            "ema_9": ema_9,
            "ema_21": ema_21,
            "ema_50": ema_50,
            "bb_upper": bb_upper,
            "bb_lower": bb_lower,
            "bb_middle": (bb_upper + bb_lower) / 2,
            "rsi_14": rsi,
            "vwap": vwap,
            "volume": volume,
            "patterns_detected": patterns or ["bull_flag", "ema_cross_up"],
        },
        "extraction_confidence": 0.95,
        "pattern_details": [],
    }


def test_full_lifecycle_hits_tp() -> None:
    """Inject snapshot → open LONG → price rises to TP → close with win."""
    brain = Brain(context_store=ContextStore(initial_cash=100_000.0))

    # Entry tick
    entry_price = 150.0
    snapshot = _make_snapshot(price=entry_price)
    price_series = {
        "open": [148.0, 149.0, entry_price],
        "high": [149.5, 150.0, 151.0],
        "low": [147.5, 148.0, 149.0],
        "close": [149.0, 149.5, entry_price],
    }

    result = brain.evaluate(
        snapshot=snapshot,
        price_series=price_series,
        current_price=entry_price,
        timestamp="2026-05-28T10:00:00Z",
        sequence_id=1,
    )
    assert result is None, "First tick should open position, not close"
    assert brain.context.has_open_position(), "Position should be open"

    # Simulate price surging past TP
    tp_price = 160.0  # well above typical TP ~ 155-156
    snapshot2 = _make_snapshot(price=tp_price)
    closed = brain.evaluate(
        snapshot=snapshot2,
        price_series=price_series,
        current_price=tp_price,
        timestamp="2026-05-28T10:01:00Z",
        sequence_id=2,
    )

    assert closed is not None, "Trade should have closed"
    assert "pnl" in closed, "Closed trade missing pnl"
    assert "pnl_percent" in closed, "Closed trade missing pnl_percent"
    assert "result" in closed, "Closed trade missing result"
    assert closed["result"] == "win", f"Expected win, got {closed['result']}"
    assert closed["pnl"] > 0, f"Expected positive PnL, got {closed['pnl']}"

    print(f"  Trade lifecycle OK: entry={closed['entry']['price']} exit={closed['exit']['price']} pnl={closed['pnl']:.2f} result={closed['result']}")
    print("PASS: Full trade lifecycle with TP hit.")


def test_full_lifecycle_hits_sl() -> None:
    """Inject snapshot → open LONG → price drops to SL → close with loss."""
    brain = Brain(context_store=ContextStore(initial_cash=100_000.0))

    entry_price = 150.0
    snapshot = _make_snapshot(price=entry_price)
    price_series = {
        "open": [148.0, 149.0, entry_price],
        "high": [149.5, 150.0, 151.0],
        "low": [147.5, 148.0, 148.5],
        "close": [149.0, 149.5, entry_price],
    }

    brain.evaluate(
        snapshot=snapshot,
        price_series=price_series,
        current_price=entry_price,
        timestamp="2026-05-28T10:00:00Z",
        sequence_id=1,
    )
    assert brain.context.has_open_position()

    # Price crashes past SL
    sl_price = 130.0
    snapshot2 = _make_snapshot(price=sl_price)
    closed = brain.evaluate(
        snapshot=snapshot2,
        price_series=price_series,
        current_price=sl_price,
        timestamp="2026-05-28T10:01:00Z",
        sequence_id=2,
    )

    assert closed is not None
    assert closed["result"] == "loss", f"Expected loss, got {closed['result']}"
    assert closed["pnl"] < 0, f"Expected negative PnL, got {closed['pnl']}"
    print(f"  Trade lifecycle OK: entry={closed['entry']['price']} exit={closed['exit']['price']} pnl={closed['pnl']:.2f} result={closed['result']}")
    print("PASS: Full trade lifecycle with SL hit.")


def test_50_random_ticks_no_crash() -> None:
    """Run 50 randomized indicator snapshots; verify no exceptions and
    all closed trades have required fields."""
    import random

    brain = Brain(context_store=ContextStore(initial_cash=100_000.0))
    random.seed(42)

    closed_trades: list[dict] = []

    for i in range(50):
        price = random.uniform(80.0, 200.0)
        ema_9 = price * random.uniform(0.98, 1.02)
        ema_21 = price * random.uniform(0.97, 1.03)
        ema_50 = price * random.uniform(0.95, 1.05)
        bb_u = price * random.uniform(1.02, 1.08)
        bb_l = price * random.uniform(0.92, 0.98)
        rsi = random.uniform(20.0, 80.0)
        vwap = price * random.uniform(0.99, 1.01)

        snapshot = _make_snapshot(
            price=price,
            ema_9=ema_9,
            ema_21=ema_21,
            ema_50=ema_50,
            bb_upper=bb_u,
            bb_lower=bb_l,
            rsi=rsi,
            vwap=vwap,
            patterns=random.choice([
                ["bull_flag"],
                ["bear_flag"],
                ["ema_cross_up"],
                ["ema_cross_down"],
                ["double_top"],
                ["double_bottom"],
                [],
            ]),
        )
        price_series = {
            "open": [price * 0.99, price * 0.995, price],
            "high": [price * 1.01, price * 1.005, price * 1.002],
            "low": [price * 0.98, price * 0.985, price * 0.99],
            "close": [price * 0.995, price, price],
        }

        result = brain.evaluate(
            snapshot=snapshot,
            price_series=price_series,
            current_price=price,
            timestamp=f"2026-05-28T10:{i:02d}:00Z",
            sequence_id=i,
        )
        if result:
            closed_trades.append(result)

    # Validate all closed trades
    for trade in closed_trades:
        assert "pnl" in trade, f"Missing pnl: {trade}"
        assert "pnl_percent" in trade, f"Missing pnl_percent: {trade}"
        assert "result" in trade, f"Missing result: {trade}"
        assert trade["result"] in ("win", "loss", "neutral"), f"Invalid result: {trade['result']}"

    # ContextStore equity should stay positive (no insolvency bug)
    snap = brain.context.snapshot()
    assert snap.equity >= 0, f"Equity went negative: {snap.equity}"

    print(f"  50 ticks completed. Closed trades: {len(closed_trades)}. Final equity: {snap.equity:.2f}")
    print("PASS: 50 randomized ticks without crashes.")


if __name__ == "__main__":
    print("Running Phase 2 integration tests...\n")
    test_full_lifecycle_hits_tp()
    print()
    test_full_lifecycle_hits_sl()
    print()
    test_50_random_ticks_no_crash()
    print("\nAll Phase 2 tests passed.")
