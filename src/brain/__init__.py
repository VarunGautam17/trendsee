"""Brain package — decision-making core."""

from src.brain.context_store import ContextStore, PortfolioSnapshot, Position
from src.brain.risk_manager import RiskManager
from src.brain.signal_aggregator import SignalAggregator
from src.brain.signal_emitter import SignalEmitter
from src.brain.strategy_registry import StrategyRegistry

__all__ = [
    "Brain",
    "ContextStore",
    "PortfolioSnapshot",
    "Position",
    "RiskManager",
    "SignalAggregator",
    "SignalEmitter",
    "StrategyRegistry",
]


class Brain:
    """Orchestrates the full decision pipeline.

    Brain -> Execution Engine -> Simulator
    """

    def __init__(
        self,
        context_store: ContextStore | None = None,
        max_drawdown: float = 15.0,
        daily_cap: int = 10,
        ai_layer=None,
        feedback_loop=None,
    ) -> None:
        self.context = context_store or ContextStore()
        self.registry = StrategyRegistry()
        self.aggregator = SignalAggregator()
        self.risk = RiskManager(self.context, max_drawdown_percent=max_drawdown, daily_trade_cap=daily_cap)
        self.emitter = SignalEmitter()
        self.ai_layer = ai_layer
        self.feedback_loop = feedback_loop

        # Recent trade context (last 5)
        self._recent_trades: list[dict] = []
        self._entry_snapshots: dict[str, dict] = {}

    def evaluate(
        self,
        snapshot: dict,
        price_series: dict | None = None,
        ai_prediction: dict | None = None,
        current_price: float | None = None,
        timestamp: str = "",
        sequence_id: int = -1,
    ) -> dict | None:
        """Run one full decision cycle.

        Returns the closed trade record if a position was exited this tick,
        or None otherwise.
        """
        from src.execution import FilterChain, RiskRewardCalc, SizingEngine, SLTPAllocator
        from src.simulator import ExitEngine, PositionLedger

        # 1. Update unrealized PnL if we have a current price
        if current_price is not None:
            self.context.update_unrealized(current_price)

        # 2. Check if an open position should be closed
        exit_engine = ExitEngine(self.context)
        indicators = snapshot.get("indicators", {})
        current_patterns = indicators.get("patterns_detected", [])
        closed_trade = exit_engine.evaluate(
            current_price or indicators.get("price", 0.0),
            timestamp,
            current_patterns,
        )
        if closed_trade:
            self._recent_trades.append(closed_trade)
            if len(self._recent_trades) > 5:
                self._recent_trades.pop(0)
            # Run feedback loop if configured
            if self.feedback_loop is not None:
                tid = closed_trade.get("trade_id")
                entry_snap = self._entry_snapshots.pop(tid, {}) if tid else {}
                self.feedback_loop.on_trade_closed(closed_trade, entry_snap)
            return closed_trade

        # 3. Auto-fetch AI prediction if not provided and layer configured
        if ai_prediction is None and self.ai_layer is not None:
            try:
                ai_prediction = self.ai_layer.predict(snapshot)
            except Exception as exc:
                logger = __import__("src.utils.logger", fromlist=["get_logger"]).get_logger("trendsee.brain")
                logger.warning("AI layer failed: %s; continuing without prediction.", exc)

        # 4. No open position -> evaluate strategies for new signal
        strategy_signals = self.registry.evaluate_all(snapshot, self._recent_trades)
        raw_signal = self.aggregator.aggregate(strategy_signals, ai_prediction, self._recent_trades)
        risk_filtered = self.risk.check(raw_signal)
        trade_signal = self.emitter.emit(risk_filtered, timestamp, sequence_id)

        if trade_signal is None:
            return None

        # 4. Execution engine
        filter_chain = FilterChain()
        filtered = filter_chain.filter(trade_signal, indicators)
        if filtered is None:
            return None

        # Set entry price from current price
        filtered["entry_price"] = current_price or indicators.get("price", 0.0)

        sltp = SLTPAllocator()
        with_sltp = sltp.allocate(filtered, price_series or {})

        rr_calc = RiskRewardCalc()
        with_rr = rr_calc.check(with_sltp)
        if with_rr is None:
            return None

        sizer = SizingEngine(self.context)
        final_signal = sizer.size(with_rr)

        # 5. Open position
        ledger = PositionLedger(self.context)
        trade_id = ledger.open(final_signal, final_signal["entry_price"], timestamp)
        if trade_id:
            logger = __import__("src.utils.logger", fromlist=["get_logger"]).get_logger("trendsee.brain")
            logger.info(
                "Brain opened trade %s (%s) at %.2f",
                trade_id, final_signal["action"], final_signal["entry_price"],
            )
            # Store snapshot for postmortem analysis later
            self._entry_snapshots[trade_id] = snapshot
            # Log decision
            if self.feedback_loop is not None:
                self.feedback_loop.decision_log.append({
                    "type": "open_position",
                    "trade_id": trade_id,
                    "signal": final_signal,
                    "snapshot": snapshot,
                })

        return None
