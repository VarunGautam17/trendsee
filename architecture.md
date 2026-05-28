# Architecture: Automated Trading Analysis and Reinforcement Learning Dashboard

## 1. High-Level System Diagram

```
+-------------------+     +---------------------------+     +----------------------+
|  Screen Capture   |---->|  Visual Technical         |---->|     AI Layer         |
|  & Ingestion      |     |  Analysis Engine          |     |  (Gemini / Fallback) |
|  (1-min trigger)  |     |  (Indicator Extraction)   |     |                      |
+-------------------+     +---------------------------+     +----------+-----------+
                                                                      |
                                                                      v
+-------------------+     +---------------------------+     +----------------------+
|       Brain       |<----|   Execution Engine        |<---->|   Trade Simulator    |
|  (Decision Core)  |     |  (SL / TP / RR Filter)    |     |  (PnL & Outcome)     |
+-------------------+     +---------------------------+     +----------+-----------+
        |                                                           |
        v                                                           v
+-------------------+     +---------------------------+     +----------------------+
|  Tkinter Live UI  |     |  Confidence Logging &     |<---->|   Postmortem System  |
|  (Control Panel)  |     |  RL Feedback Loop         |     |  (Auto-Rule Gen)     |
+-------------------+     +---------------------------+     +----------------------+
                                      |
                                      v
+-------------------+     +---------------------------+
|  Backtesting &    |<----|   Threaded Orchestrator   |
|  Dashboard        |     |    (TradingBot)           |
|  (1-Month View)   |     +---------------------------+
+-------------------+
```

---

## 2. Module Breakdown

### 2.1 Automated Screen Capture & Ingestion

**Responsibility:** Produce a continuous stream of chart images at 1-minute intervals and queue them for downstream processing.

**Components:**
| Component | Role |
|-----------|------|
| `Scheduler` | Triggers the capture event every 60 seconds using a cron-like or interval timer. |
| `CaptureAdapter` | Simulates screenshotting. In production, could interface with a headless browser or OS-level capture API. In dev/test, reads from a synthetic chart generator or pre-recorded image folder. |
| `IngestionQueue` | A thread-safe FIFO queue (e.g., Redis queue, in-memory `asyncio.Queue`, or message broker) that holds raw images with timestamps. |
| `BufferManager` | Maintains a rolling window of the last N images for replay/backtesting. |

**Data Contract:**
```json
{
  "timestamp": "2026-05-28T07:00:00Z",
  "source": "synthetic_generator_v1",
  "image_bytes": "<base64_or_binary>",
  "sequence_id": 1847
}
```

**Tech Options:** Python `asyncio` + `Pillow` for synthetic generation; `pyautogui` or `mss` for real capture.

---

### 2.2 Visual Technical Analysis Engine

**Responsibility:** Convert raw chart images into structured indicator data.

**Components:**
| Component | Role |
|-----------|------|
| `Preprocessor` | Normalizes image (resize, denoise, grayscale/color channel split) to ensure consistent inputs. |
| `LineDetector` | Uses computer vision (Hough transform, edge detection, or deep-learning segmentation) to isolate EMA and VWAP lines. |
| `BandDetector` | Identifies Bollinger Band envelopes and RSI oscillator levels from sub-panels or overlays. |
| `PatternRecognizer` | Applies a hybrid rule-based + lightweight ML model to detect patterns (head & shoulders, flags, breakouts, candlestick shapes). |
| `VolumeParser` | OCR or bar-height heuristics to read volume values from the chart overlay. |
| `FeatureEncoder` | Aggregates all extractions into a normalized feature vector. |

**Data Contract (Output):**
```json
{
  "timestamp": "2026-05-28T07:00:00Z",
  "sequence_id": 1847,
  "indicators": {
    "price": 145.32,
    "ema_9": 144.89,
    "ema_21": 144.10,
    "ema_50": 142.55,
    "bb_upper": 146.20,
    "bb_lower": 143.40,
    "rsi_14": 58.2,
    "vwap": 144.95,
    "volume": 482100,
    "patterns_detected": ["bull_flag", "ema_cross_up"]
  },
  "extraction_confidence": 0.93
}
```

**Tech Options:** OpenCV for classical CV; ONNXRuntime or TensorFlow Lite for lightweight pattern models.

---

### 2.3 AI Prediction Layer

**Responsibility:** Provide a directional bias (LONG / SHORT / WAIT) by querying an external AI service or falling back to an internal simulator.

**Components:**
| Component | Role |
|-----------|------|
| `APIClient` | Wraps the external AI API (e.g., Gemini) with retry, timeout, and rate-limit handling. |
| `PromptBuilder` | Converts the indicator snapshot into a textual or structured prompt for the API. |
| `FallbackEngine` | Deterministic rule-based predictor that mirrors the API contract when the external service is unavailable. |
| `PredictionCache` | Short-term LRU cache to avoid redundant API calls within a configurable window. |

**Data Contract (AI Prediction):**
```json
{
  "timestamp": "2026-05-28T07:00:00Z",
  "prediction": "LONG",
  "confidence": 0.84,
  "source": "gemini_api",
  "rationale": "EMA cross up above VWAP with increasing volume"
}
```

**Tech Options:** `google-generativeai` SDK or generic HTTP client; pure-Python fallback.

---

### 2.4 The 'Brain' (Decision-Making Function)

**Responsibility:** Evaluate indicator snapshots and emit trade signals.

**Components:**
| Component | Role |
|-----------|------|
| `ContextStore` | Holds current portfolio state (cash, open positions, unrealized PnL). |
| `StrategyRegistry` | Pluggable container for active strategies. Each strategy exposes an `evaluate(snapshot, recent_context) -> Signal` interface. |
| `SignalAggregator` | If multiple strategies fire, resolves conflicts (e.g., majority vote, weighted confidence, or highest-confidence wins). |
| `RiskManager` | Filters signals through position-size limits, max-drawdown guards, and daily trade caps. |
| `SignalEmitter` | Outputs a finalized trade signal or HOLD. |

**Data Contract (Trade Signal):**
```json
{
  "timestamp": "2026-05-28T07:00:00Z",
  "action": "BUY",
  "symbol": "SIMULATED_TICKER",
  "entry_price": 145.32,
  "position_size": 10,
  "strategy_id": "bull_flag_vwap_bounce",
  "confidence": 0.78,
  "ai_prediction": "LONG",
  "recent_context": "2 wins, 1 loss in last 3 trades",
  "sequence_id": 1847
}
```

**Tech Options:** Pure Python function/classes; NumPy for vectorized rule evaluation.

---

### 2.5 Execution Engine

**Responsibility:** Filter and refine raw Brain signals into actionable simulated trades with defined risk parameters.

**Components:**
| Component | Role |
|-----------|------|
| `FilterChain` | Applies technical filters such as Bollinger Band position and RSI overbought/oversold checks to reject low-quality signals. |
| `SLTPAllocator` | Computes stop-loss (SL) and take-profit (TP) levels based on ATR or fixed percentage. |
| `RiskRewardCalc` | Ensures the trade meets a minimum risk-reward ratio (e.g., 1:2) before acceptance. |
| `SizingEngine` | Determines position size based on account equity and max risk per trade. |

**Data Contract (Refined Trade):**
```json
{
  "timestamp": "2026-05-28T07:00:00Z",
  "action": "BUY",
  "symbol": "SIMULATED_TICKER",
  "entry_price": 145.32,
  "stop_loss": 143.50,
  "take_profit": 149.00,
  "risk_reward": 2.1,
  "position_size": 5,
  "strategy_id": "bull_flag_vwap_bounce",
  "confidence": 0.78
}
```

---

### 2.6 Trade Simulator

**Responsibility:** Execute the simulated trade and determine the outcome after a configurable hold period or exit condition.

**Components:**
| Component | Role |
|-----------|------|
| `PositionLedger` | Records open positions with metadata. |
| `ExitEngine` | Monitors subsequent indicator snapshots to decide when to close (e.g., stop-loss, take-profit, time-based exit, or pattern reversal). |
| `PnLCalculator` | Computes profit/loss per closed trade. |

**Data Contract (Closed Trade):**
```json
{
  "trade_id": "uuid",
  "entry": { "timestamp": "...", "price": 145.32, "confidence": 0.78 },
  "exit": { "timestamp": "...", "price": 147.10 },
  "pnl": 17.80,
  "pnl_percent": 1.22,
  "strategy_id": "bull_flag_vwap_bounce",
  "result": "win"
}
```

---

### 2.7 Confidence Logging & RL Feedback Loop

**Responsibility:** Persist every trade decision and update strategy confidence based on outcomes.

**Components:**
| Component | Role |
|-----------|------|
| `DecisionLog` | Immutable append-only store of every signal emitted by the Brain. |
| `OutcomeLog` | Links trade IDs to closed-trade results. |
| `ConfidenceScorer` | Maintains a per-strategy confidence score (0.0 – 1.0). |
| `RLUpdater` | Applies reinforcement update rules: success → boost weight; failure → reduce weight + log reason code. |
| `DecayScheduler` | Applies time-based decay to older scores so recent market regime changes are reflected. |
| `ConsecutiveLossGuard` | Temporarily throttles a strategy after N consecutive losses. |
| `PostmortemSystem` | Analyzes closed losing trades to detect anti-patterns and auto-generates new guard-rules for the Brain. |
| `PatternDB` | JSON-backed store of pattern statistics with replay support for offline calibration. |

**Update Rules:**
```
new_confidence = old_confidence + alpha * (reward - old_confidence)
reward = +1 for win, -1 for loss, 0 for hold

consecutive_loss_penalty = max(0, old_confidence - beta * streak_length)
```

**Tech Options:** JSON files under `data/` for portability; SQLite/PostgreSQL optional for large-scale logs; Pandas for in-memory rolling statistics.

---

### 2.8 Backtesting & Performance Dashboard

**Responsibility:** Provide an interactive UI summarizing a 1-month backtesting window.

**Components:**
| Component | Role |
|-----------|------|
| `DataAPI` | REST or WebSocket endpoints serving aggregated metrics, trade history, and pattern frequencies. |
| `AnalyticsEngine` | Pre-computes win/loss ratios, strategy rankings, equity curves, and Sharpe-like metrics. |
| `TkinterUI` | Live desktop control panel with start/stop buttons, manual cycle trigger, live log viewer, and real-time stats. |
| `Frontend` | React/Vue-based SPA rendering charts and tables. |
| `ChartRenderer` | Uses a charting library (e.g., Recharts, Chart.js, or Lightweight Charts) to draw equity curves and indicator overlays. |

**Key Views:**
- **Overview:** Equity curve, total trades, net PnL, win rate.
- **Strategy Rankings:** Sortable table by win rate, total profit, average return per trade.
- **Pattern Log:** Calendar/heatmap of detected patterns.
- **Trade Detail:** Drill-down modal for individual trade lifecycle.

**Tech Options:** FastAPI/Flask backend; React + Recharts frontend; Tkinter for live desktop control.

---

### 2.9 Threaded Orchestrator (TradingBot)

**Responsibility:** Coordinate the trading loop, UI updates, and I/O safely across threads without blocking or crashing.

**Components:**
| Component | Role |
|-----------|------|
| `TradingBot` | Main thread-safe controller that owns the event loop and manages lifecycle (start, stop, manual cycle). |
| `WorkerThread` | Runs the capture → analysis → AI → brain → execution → simulate pipeline independently of the UI thread. |
| `UISyncQueue` | Thread-safe queue that streams log lines and stats from the worker to the Tkinter UI. |
| `ShutdownHandler` | Gracefully stops threads, flushes JSON buffers, and closes open positions on exit. |

**Tech Options:** Python `threading` module with `queue.Queue`; `tkinter` main loop on the main thread.

---

## 3. Data Flow

1. **Scheduler** fires every minute (or 10s in high-frequency mode) → `CaptureAdapter` produces image → `IngestionQueue`.
2. **Analysis Engine** pulls image → `Preprocessor` → `LineDetector`/`BandDetector`/`PatternRecognizer`/`VolumeParser` → `FeatureEncoder` → structured indicator JSON.
3. **AI Layer** receives indicator JSON → `PromptBuilder` → `APIClient` (or `FallbackEngine`) → directional bias (`LONG`/`SHORT`/`WAIT`).
4. **Brain** receives indicators + AI bias + `recent_context` → `StrategyRegistry` evaluates → `SignalAggregator` resolves conflicts → `SignalEmitter` produces raw signal (or HOLD).
5. **Execution Engine** receives raw signal → `FilterChain` (BB/RSI checks) → `SLTPAllocator` → `RiskRewardCalc` → `SizingEngine` → refined trade or rejection.
6. If trade is accepted:
   - `DecisionLog` records confidence & context.
   - `PositionLedger` opens simulated position.
7. **Trade Simulator** (`ExitEngine`) monitors future snapshots → closes position → `PnLCalculator` computes result → `OutcomeLog`.
8. **PostmortemSystem** reads losing trades → analyzes indicator divergence → auto-generates guard-rules → writes to `PatternDB`.
9. **RLUpdater** reads outcome → updates `ConfidenceScorer` and applies `ConsecutiveLossGuard` if needed.
10. **TkinterUI** receives live updates via `UISyncQueue` while the **Dashboard** polls `DataAPI` for historical 1-month views.

---

## 4. Tech Stack Recommendations

| Layer | Recommended Stack |
|-------|-------------------|
| Ingestion | Python, `asyncio`, `Pillow`, `mss` |
| CV / Analysis | Python, OpenCV, ONNXRuntime |
| AI Prediction | `google-generativeai` or generic REST client |
| Brain & RL | Python, NumPy, Pandas |
| Data Store | JSON files under `data/` (portable); SQLite/PostgreSQL (scalable) |
| Backend API | FastAPI |
| Live UI | Tkinter (desktop control panel) |
| Frontend | React, TailwindCSS, Recharts (backtesting dashboard) |
| Scheduling | `APScheduler`, `threading.Timer`, or OS cron |
| Deployment | Docker, optional Docker Compose |

---

## 5. Scalability & Extensibility Notes

- **Pluggable Strategies:** The `StrategyRegistry` should load strategies from a dedicated folder/config. New strategies require only a class implementing `evaluate(snapshot, recent_context)`.
- **Replay Mode:** The `BufferManager` + synthetic data source allow full replay of a historical day for debugging. The `PatternDB` supports offline replay and confidence calibration.
- **Model Swapping:** The `PatternRecognizer` can swap between rule-based heuristics and a trained CNN without changing downstream contracts. The `AI Layer` can swap API providers or run fully offline via `FallbackEngine`.
- **Auto-Evolution:** The `PostmortemSystem` enables the bot to generate its own guard-rules over time, reducing manual strategy tuning.
- **Real Money Guardrails:** If ever connected to a live broker, the `RiskManager` and `ExecutionEngine` should enforce hard kill-switches separate from the Brain logic.

---

## 6. File Structure (Proposed)

```
Trendsee/
├── Problem Statement.md
├── architecture.md
├── src/
│   ├── ingestion/
│   │   ├── scheduler.py
│   │   ├── capture_adapter.py
│   │   └── buffer_manager.py
│   ├── analysis/
│   │   ├── preprocessor.py
│   │   ├── line_detector.py
│   │   ├── pattern_recognizer.py
│   │   ├── volume_parser.py
│   │   └── feature_encoder.py
│   ├── brain/
│   │   ├── context_store.py
│   │   ├── strategy_registry.py
│   │   ├── risk_manager.py
│   │   └── signal_emitter.py
│   ├── ai_layer/
│   │   ├── api_client.py
│   │   ├── prompt_builder.py
│   │   └── fallback_engine.py
│   ├── execution/
│   │   ├── filter_chain.py
│   │   ├── sltp_allocator.py
│   │   ├── risk_reward_calc.py
│   │   └── sizing_engine.py
│   ├── simulator/
│   │   ├── position_ledger.py
│   │   ├── exit_engine.py
│   │   └── pnl_calculator.py
│   ├── feedback/
│   │   ├── decision_log.py
│   │   ├── rl_updater.py
│   │   ├── confidence_scorer.py
│   │   ├── postmortem_system.py
│   │   └── pattern_db.py
│   ├── ui/
│   │   └── tkinter_ui.py
│   ├── dashboard/
│   │   ├── api.py
│   │   ├── analytics_engine.py
│   │   └── frontend/          # React app
│   └── main.py
├── tests/
├── data/
│   ├── trades/
│   ├── patterns/
│   └── synthetic_charts/
└── requirements.txt
```
