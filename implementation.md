# Implementation Plan: Trendsee

## Overview

This document breaks the Trendsee build into 8 sequential phases. Each phase lists the architecture components involved, concrete tasks, deliverables, and verification criteria.

---

## Phase 0: Foundation & Setup

**Objective:** Initialize the repository, dependencies, folder structure, and a basic entry point.

**Architecture Components:** All (scaffold only)

**Context Alignment:** Establishes the JSON persistence model under `data/` and thread-safe scaffolding.

### Tasks
1. Create folder structure from `architecture.md` §6.
2. Write `requirements.txt` with pinned versions: `opencv-python`, `Pillow`, `numpy`, `pandas`, `fastapi`, `uvicorn`, `tk`, `google-generativeai`, `APScheduler`.
3. Create `data/trades/`, `data/patterns/`, `data/synthetic_charts/` directories with `.gitkeep`.
4. Implement `src/utils/json_persistence.py`: thread-safe read/write helpers with atomic temp-file + rename strategy.
5. Implement `src/utils/logger.py`: structured logger that both writes to `data/logs/` and pushes to an in-memory ring buffer for the live UI.
6. Write `src/main.py`: minimal CLI entry point that instantiates the orchestrator and handles `KeyboardInterrupt` gracefully.

**Deliverables**
- Runnable `main.py` that logs "Trendsee initialized" and exits cleanly.
- Thread-safe JSON helper verified by concurrent write tests.

**Verification**
- `python src/main.py` executes without import errors.
- Unit test: 10 threads write different JSON objects concurrently; no corruption after 100 iterations.

---

## Phase 1: Ingestion & Visual Analysis Pipeline

**Objective:** Generate or capture chart images and convert them into structured indicator data.

**Architecture Components:** `Scheduler`, `CaptureAdapter`, `IngestionQueue`, `BufferManager`, `Preprocessor`, `LineDetector`, `BandDetector`, `PatternRecognizer`, `VolumeParser`, `FeatureEncoder`

**Problem Statement Alignment:** §1 (Screen Capture), §2 (Visual Technical Analysis Engine)

### Tasks
1. **Scheduler & Ingestion**
   - Implement `src/ingestion/scheduler.py`: configurable tick interval (default 60s, dev mode 10s).
   - Implement `src/ingestion/capture_adapter.py`: `SyntheticGenerator` class using `matplotlib` + `Pillow` to render OHLC candlesticks with overlaid EMA 9/21/50, BB, VWAP, volume bars, and RSI sub-panel. Save to `data/synthetic_charts/`.
   - Implement `src/ingestion/buffer_manager.py`: rolling circular buffer of last 1440 images (24h replay).
   - Wire them together in `src/ingestion/__init__.py` so `scheduler.tick()` emits a capture event.

2. **Visual Analysis**
   - Implement `src/analysis/preprocessor.py`: resize to 800x600, grayscale conversion, edge enhancement.
   - Implement `src/analysis/line_detector.py`: Hough transform to detect EMA lines and VWAP line. Return slope + intercept per line.
   - Implement `src/analysis/band_detector.py`: detect BB envelope boundaries from horizontal line clusters; parse RSI value from the lower sub-panel via color masking + OCR heuristic.
   - Implement `src/analysis/pattern_recognizer.py`: rule-based detection for `bull_flag`, `bear_flag`, `double_top`, `double_bottom`, `ema_cross_up`, `ema_cross_down`. Each pattern returns `{pattern_id, confidence, bounding_box}`.
   - Implement `src/analysis/volume_parser.py`: bar-height heuristics to extract relative volume.
   - Implement `src/analysis/feature_encoder.py`: aggregates all sub-module outputs into the canonical indicator JSON defined in `architecture.md` §2.2.

3. **Integration Test**
   - Write `tests/test_analysis_pipeline.py`: generate 10 synthetic charts → run analysis → assert all expected keys exist in the JSON output.

**Deliverables**
- `python -m src.ingestion.scheduler --dev` generates a chart every 10 seconds.
- Analysis pipeline processes a single image in < 5 seconds on a standard laptop.
- Output JSON contains `ema_9`, `ema_21`, `ema_50`, `bb_upper`, `bb_lower`, `rsi_14`, `vwap`, `volume`, `patterns_detected`.

**Verification**
- Run ingestion + analysis on 100 synthetic charts. Log average processing latency. Target: < 30s end-to-end.
- Manual inspection: open 5 generated images and compare `line_detector` outputs to visual ground truth.

---

## Phase 2: Brain, Execution Engine & Trade Simulator

**Objective:** Build the decision core, risk filter, and simulated trade lifecycle.

**Architecture Components:** `ContextStore`, `StrategyRegistry`, `SignalAggregator`, `RiskManager`, `SignalEmitter`, `FilterChain`, `SLTPAllocator`, `RiskRewardCalc`, `SizingEngine`, `PositionLedger`, `ExitEngine`, `PnLCalculator`

**Problem Statement Alignment:** §3 (Brain), implicitly §2.5/§4 (Execution with SL/TP/RR)

### Tasks
1. **Brain**
   - Implement `src/brain/context_store.py`: portfolio state (cash, equity, open positions, unrealized PnL).
   - Implement `src/brain/strategy_registry.py`: load strategies from `src/brain/strategies/` folder. Each strategy is a class with `evaluate(snapshot, recent_context)`.
   - Ship three built-in strategies: `EmaCrossStrategy`, `VwapBounceStrategy`, `PatternBreakoutStrategy`.
   - Implement `src/brain/signal_aggregator.py`: weighted-confidence resolver. If AI prediction is available, weight it at 30% and strategy consensus at 70%.
   - Implement `src/brain/risk_manager.py`: max 1 open position at a time, daily trade cap = 10, max drawdown guard = 15%.
   - Implement `src/brain/signal_emitter.py`: emits raw signal JSON.

2. **Execution Engine**
   - Implement `src/execution/filter_chain.py`: reject signals when RSI > 70 (LONG) or RSI < 30 (SHORT), or price outside BB bands in the wrong direction.
   - Implement `src/execution/sltp_allocator.py`: SL = entry − 1.5×ATR; TP = entry + 3×ATR (for LONG; invert for SHORT).
   - Implement `src/execution/risk_reward_calc.py`: enforce minimum RR = 1.5.
   - Implement `src/execution/sizing_engine.py`: risk 1% of equity per trade.

3. **Trade Simulator**
   - Implement `src/simulator/position_ledger.py`: record open positions with entry metadata.
   - Implement `src/simulator/exit_engine.py`: on each new tick, check if current price hits SL, TP, or a pattern reversal triggers early exit.
   - Implement `src/simulator/pnl_calculator.py`: compute absolute and percentage PnL on close.

4. **Integration**
   - Wire Brain → Execution → Simulator in `src/brain/__init__.py`.
   - Write `tests/test_trade_lifecycle.py`: inject a known indicator snapshot → assert a trade is opened → simulate price hitting TP → assert closed with positive PnL.

**Deliverables**
- End-to-end trade lifecycle works: signal → open position → monitor → close → PnL logged.
- All SL, TP, RR, and position size values are populated in the trade record.

**Verification**
- Run 50 simulated ticks with randomized indicator snapshots. No exceptions. All closed trades have `pnl`, `pnl_percent`, `result` fields.
- `ContextStore` equity curve is monotonically consistent (no jumps from calculation bugs).

---

## Phase 3: AI Prediction Layer

**Objective:** Integrate an external AI service for directional bias with a deterministic fallback.

**Architecture Components:** `APIClient`, `PromptBuilder`, `FallbackEngine`, `PredictionCache`

**Problem Statement Alignment:** §2.5 (AI Prediction Layer)

### Tasks
1. Implement `src/ai_layer/prompt_builder.py`: converts the indicator JSON into a concise textual prompt for Gemini. Example: *"Price 145.32, EMA9 144.89, RSI 58.2, patterns: bull_flag. Predict LONG, SHORT, or WAIT with confidence 0–1."*
2. Implement `src/ai_layer/api_client.py`: wraps Gemini SDK. Handles timeout (5s), retry (2 retries), and rate-limit exceptions. Returns `{prediction, confidence, rationale, source}`.
3. Implement `src/ai_layer/fallback_engine.py`: deterministic rules mirroring the API contract. Example: if `ema_9 > ema_21` and `rsi_14 < 70` → `LONG` with confidence 0.6.
4. Implement `src/ai_layer/prediction_cache.py`: LRU cache keyed by indicator hash, TTL = 60 seconds.
5. Wire AI layer into the Brain pipeline so `SignalAggregator` consumes the prediction.
6. Add `AI_API_KEY` to `.env` template (never commit real key).

**Deliverables**
- `python -m src.ai_layer.fallback_engine` prints a prediction for a hardcoded test snapshot.
- Brain pipeline works with both API and fallback modes (toggle via config).

**Verification**
- Disable internet → run 20 ticks → confirm `FallbackEngine` activates and Brain still produces signals.
- Enable internet → run 20 ticks → confirm caching reduces API calls when indicators are stable.

---

## Phase 4: Learning, Feedback Loop & Postmortem

**Objective:** Implement confidence scoring, reinforcement updates, consecutive-loss guards, and auto-rule generation.

**Architecture Components:** `DecisionLog`, `OutcomeLog`, `ConfidenceScorer`, `RLUpdater`, `ConsecutiveLossGuard`, `PostmortemSystem`, `PatternDB`

**Problem Statement Alignment:** §4 (Confidence Logging & RL Feedback Loop)

### Tasks
1. **Logging**
   - Implement `src/feedback/decision_log.py`: append-only JSON lines file under `data/trades/decisions.jsonl`.
   - Implement `src/feedback/outcome_log.py`: links trade IDs to closed outcomes.

2. **Confidence & RL**
   - Implement `src/feedback/confidence_scorer.py`: per-strategy score stored in `data/patterns/confidence.json`.
   - Implement `src/feedback/rl_updater.py`: applies `new_confidence = old + alpha*(reward − old)` after each trade. Default `alpha = 0.1`.
   - Implement `src/feedback/consecutive_loss_guard.py`: if a strategy hits 3 consecutive losses, reduce its max confidence by 0.2 and emit a warning log.

3. **Postmortem**
   - Implement `src/feedback/postmortem_system.py`: on a loss, compare the indicator snapshot at entry vs. exit. If price moved opposite to the EMA slope expectation, generate a guard-rule: *"Reject LONG if EMA slope < 0.001 at entry."*
   - Auto-inject new rules into `src/brain/strategies/` as a dynamically loaded module.

4. **PatternDB**
   - Implement `src/feedback/pattern_db.py`: JSON store of `{pattern_id, win_count, loss_count, avg_pnl, last_updated}`.

5. **Integration Test**
   - Write `tests/test_feedback_loop.py`: simulate 10 wins and 5 losses for one strategy → assert confidence increased then decreased → assert guard-rule was generated after a streak.

**Deliverables**
- `data/patterns/confidence.json` updates after every closed trade.
- Postmortem generates at least one new rule file in `src/brain/strategies/auto_rules/` after a losing streak.

**Verification**
- Run a 100-tick simulation. Plot per-strategy confidence from `confidence.json`. Trend should reflect win/loss sequence.
- Verify `ConsecutiveLossGuard` throttles a strategy after 3 losses by checking that its subsequent signals have reduced confidence.

---

## Phase 5: Live Tkinter Control Panel

**Objective:** Build a responsive desktop GUI for real-time monitoring and manual control.

**Architecture Components:** `TkinterUI`, `TradingBot`, `WorkerThread`, `UISyncQueue`, `ShutdownHandler`

**Problem Statement Alignment:** §5 (Live Control Panel)

### Tasks
1. Implement `src/ui/tkinter_ui.py`:
   - **Start / Stop / Manual Cycle** buttons.
   - **Live Log Panel:** Scrolling `Text` widget fed by `UISyncQueue`.
   - **Stats Panel:** Labels for current equity, open PnL, win rate today, last trade result, current strategy confidence scores.
   - **Status Bar:** "Idle / Running / Stopping" indicator.
2. Implement `src/orchestrator/trading_bot.py` (rename from main orchestrator):
   - Owns the worker thread.
   - Exposes `start()`, `stop()`, `manual_cycle()` methods.
   - On stop: set threading event, join worker, flush JSON buffers.
3. Implement `src/orchestrator/worker_thread.py`:
   - Loop: tick → capture → analysis → AI → brain → execution → simulate → feedback.
   - Pushes log lines and stats snapshots into `UISyncQueue`.
4. Implement `src/orchestrator/shutdown_handler.py`: catches SIGINT / window-close → triggers graceful stop.
5. Wire UI + orchestrator in `src/main.py` so default mode launches Tkinter.

**Deliverables**
- `python src/main.py` opens a Tkinter window.
- Clicking **Start** begins the trading loop; **Stop** halts it cleanly; **Manual Cycle** executes one full tick.
- Stats panel updates in real time as trades occur.

**Verification**
- Start → let run for 20 ticks → click Stop → confirm no zombie threads via `threading.enumerate()`.
- Close window mid-run → confirm `data/` JSON files are not corrupted.

---

## Phase 6: Web Dashboard & Backtesting API

**Objective:** Serve historical data and render a 1-month analytics dashboard.

**Architecture Components:** `DataAPI`, `AnalyticsEngine`, `Frontend`, `ChartRenderer`

**Problem Statement Alignment:** §5 (Backtesting & Performance Dashboard)

### Tasks
1. **Backend**
   - Implement `src/dashboard/api.py` (FastAPI):
     - `GET /api/trades` — list all trades with filters (date range, pattern, confidence threshold).
     - `GET /api/summary` — aggregate metrics (total trades, win rate, net PnL, max drawdown).
     - `GET /api/strategies` — per-strategy rankings.
     - `GET /api/equity` — equity curve time-series.
     - `GET /api/patterns` — pattern detection frequency heatmap.
   - Implement `src/dashboard/analytics_engine.py`: pre-computes summaries from `data/trades/` on startup and refreshes every 60s.

2. **Frontend**
   - Scaffold `src/dashboard/frontend/` with React + Vite.
   - Build views:
     - **Overview:** Equity curve line chart (Recharts), KPI cards.
     - **Strategy Rankings:** Sortable table (win rate, total profit, Sharpe-like = avg_pnl / std_dev_pnl).
     - **Pattern Log:** Calendar heatmap of pattern counts.
     - **Trade Detail:** Drill-down modal with entry/exit, SL/TP, PnL, confidence.
   - Proxy API calls to FastAPI dev server.

3. **Integration**
   - Add `src/dashboard/server.py`: launches FastAPI with CORS enabled for the React dev server.
   - Update `requirements.txt` with `fastapi`, `uvicorn`, `recharts` (frontend via npm).

**Deliverables**
- `python src/dashboard/server.py` serves API on `localhost:8000`.
- `npm run dev` inside `frontend/` serves the dashboard on `localhost:5173`.
- Dashboard loads 1-month summary in < 3 seconds.

**Verification**
- Populate `data/trades/` with 200 synthetic trade records. Query `/api/summary` → assert expected totals.
- Load dashboard in browser → verify equity curve renders, strategy table sorts, and trade detail modal opens.

---

## Phase 7: Integration, Stress Testing & Polish

**Objective:** Ensure the full system is stable, performant, and well-documented.

**Architecture Components:** All

**Context Alignment:** Success metrics (§8), risk mitigation (§8), development workflow (§10)

### Tasks
1. **End-to-End Integration**
   - Run a 24-hour simulated session (accelerated: 1 tick = 1s) with all modules active.
   - Validate: no crashes, no JSON corruption, no memory leaks, UI remains responsive.

2. **Performance Profiling**
   - Profile `analysis/` pipeline with `cProfile`. If average tick > 30s, optimize `PatternRecognizer` or downscale image resolution.
   - Profile Tkinter UI thread: ensure `UISyncQueue.get_nowait()` is non-blocking.

3. **Stress Tests**
   - 500 rapid ticks with API disabled (fallback mode).
   - 500 rapid ticks with API enabled and 50% simulated failure rate.
   - Concurrent UI interactions (start/stop/manual) during active trading.

4. **Documentation**
   - Write `README.md`: installation, configuration (`.env` for API key), running the app, running tests.
   - Add inline docstrings to all public methods.
   - Create `.env.example` and `.gitignore`.

5. **Final Checklist**
   - [ ] All 8 modules from `architecture.md` are implemented.
   - [ ] All success criteria from `Problem Statement.md` are met.
   - [ ] All success metrics from `context.md` are verified.
   - [ ] `pytest tests/` passes with > 80% coverage on core logic.

**Deliverables**
- `README.md` with quick-start instructions.
- Green test suite.
- Clean `git status` (no uncommitted critical files).

**Verification**
- Run full 24h accelerated simulation → inspect logs → confirm postmortem generated rules, confidence drifted meaningfully, and dashboard displays correct 1-month summary.

---

## Appendix: Phase → File Mapping

| Phase | Primary Files Created / Modified |
|-------|----------------------------------|
| 0 | `requirements.txt`, `src/utils/`, `src/main.py`, `data/` |
| 1 | `src/ingestion/`, `src/analysis/`, `tests/test_analysis_pipeline.py` |
| 2 | `src/brain/`, `src/execution/`, `src/simulator/`, `tests/test_trade_lifecycle.py` |
| 3 | `src/ai_layer/`, `.env.example` |
| 4 | `src/feedback/`, `tests/test_feedback_loop.py` |
| 5 | `src/ui/`, `src/orchestrator/` |
| 6 | `src/dashboard/`, `src/dashboard/frontend/` |
| 7 | `README.md`, `tests/`, docs, `.gitignore` |

