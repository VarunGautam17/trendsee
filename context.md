# Context: Trendsee — Automated Trading Analysis & Reinforcement Learning Dashboard

## 1. Project Vision

Build a fully simulated, self-improving AI trading system that reads visual chart data, makes autonomous trading decisions, and continuously learns from its outcomes. The end goal is a demonstrable platform where users can observe an AI "brain" evolve its strategies over time, backed by a rich analytics dashboard and a live desktop control panel.

---

## 2. Goals & Objectives

| Goal | Description |
|------|-------------|
| **Primary** | Create an end-to-end pipeline that captures chart images → extracts technical indicators → makes simulated trades → learns from wins/losses → visualizes performance. |
| **Secondary** | Prove that a lightweight, single-language (Python) system with an optional web dashboard can simulate realistic trading behavior without live exchange connectivity. |
| **Tertiary** | Provide a reusable architecture and code scaffold for future integration with real data feeds, brokers, or more advanced computer-vision models. |

---

## 3. Target Users

- **Developers / Data Scientists** who want a working reference implementation of an AI-assisted trading loop.
- **Traders** interested in visual pattern recognition and reinforcement learning concepts.
- **Students / Researchers** studying the intersection of computer vision, reinforcement learning, and financial time-series.

---

## 4. Scope

### In Scope
- Synthetic chart generation and screen-capture simulation.
- Visual technical analysis (EMA, BB, RSI, VWAP, volume, patterns).
- External AI prediction layer (Gemini API) with deterministic fallback.
- Core decision engine ("Brain") with pluggable strategies.
- Trade execution simulation with stop-loss, take-profit, and risk-reward calculations.
- Reinforcement learning feedback loop with confidence scoring.
- Postmortem analysis and automatic rule generation from losing trades.
- Live Tkinter desktop UI (start/stop/manual cycle, logs, stats).
- 1-month backtesting web dashboard (FastAPI + React).
- Thread-safe orchestration and JSON-based persistence.

### Out of Scope (Future Considerations)
- Live exchange connectivity or real-money trading.
- High-frequency trading (sub-second latency is not a target).
- Advanced portfolio-level risk (correlation, multi-asset optimization).
- Deployment to cloud or container orchestration (Docker Compose is optional).
- Mobile-responsive UI for the backtesting dashboard.

---

## 5. Key Constraints

| Constraint | Implication |
|------------|-------------|
| **Simulated Environment Only** | No real capital is at risk. All prices, fills, and PnL are synthetic. |
| **Python-First Stack** | The core engine must be implementable in a single Python codebase for accessibility. |
| **Thread Safety** | The trading loop, UI, and file I/O must run concurrently without race conditions or crashes. |
| **JSON Persistence** | All runtime state (trades, patterns, rules) must serialize to JSON under `data/` for portability and version control friendliness. |
| **External API Volatility** | The AI prediction layer must degrade gracefully if the external API is unreachable or rate-limited. |
| **1-Minute Tick Cycle** | The system is designed around a 1-minute screenshot cadence; faster modes (e.g., 10s) are supported but secondary. |

---

## 6. Assumptions

- Chart screenshots are either synthetic (generated via `Pillow`/`matplotlib`) or pre-recorded static images.
- The external AI service (Gemini) accepts textual prompts describing indicator snapshots.
- A single synthetic ticker/asset is sufficient for the MVP; multi-asset support is architectural but not required.
- The user has a standard Python 3.10+ environment with `pip` and optionally `venv` / `conda`.
- The development machine has a display capable of running Tkinter (desktop environment or X11 forwarding).

---

## 7. Success Metrics

| Metric | Target |
|--------|--------|
| **Uptime** | Trading loop runs for 8+ hours without crashes or deadlocks. |
| **Latency** | End-to-end pipeline (capture → signal) completes in < 30 seconds. |
| **Pattern Coverage** | System recognizes ≥ 3 distinct pattern types with > 70% extraction confidence. |
| **Trade Volume** | ≥ 50 simulated trades in a 1-month backtest window. |
| **Learning Signal** | Postmortem system generates ≥ 1 new guard-rule after a sequence of losing trades. |
| **UI Reliability** | Tkinter UI remains responsive during active trading; web dashboard loads in < 3 seconds. |

---

## 8. Risk Considerations

| Risk | Mitigation |
|------|------------|
| **Overfitting to synthetic data** | Randomize chart generation parameters; inject noise; validate on multiple random seeds. |
| **API rate limits / costs** | Implement prediction caching and a robust fallback engine. |
| **Threading bugs** | Use `queue.Queue` and locks consistently; avoid shared mutable state without synchronization. |
| **Confidence drift** | Cap maximum confidence per strategy; apply decay; enforce consecutive-loss guards. |
| **JSON corruption on crash** | Write to temp files and atomic-rename; keep periodic backups. |

---

## 9. Dependencies & External Services

| Service / Library | Purpose | Fallback |
|-------------------|---------|----------|
| `google-generativeai` or REST client | AI directional prediction | Deterministic rule-based `FallbackEngine` |
| OpenCV / Pillow | Image preprocessing & synthetic chart generation | N/A (core requirement) |
| FastAPI | Web dashboard backend | Flask (lighter alternative) |
| React + Recharts | Web dashboard frontend | Vanilla HTML/JS with Chart.js |
| Tkinter | Live desktop control panel | N/A (standard library) |

---

## 10. Development Workflow

1. **Phase 1 — Core Pipeline:** Ingestion → Analysis → Brain → Simulator → JSON logs.
2. **Phase 2 — Learning Layer:** Confidence scorer, RL updater, consecutive-loss guard.
3. **Phase 3 — Execution & AI Layer:** Execution engine, AI client, prompt builder, fallback.
4. **Phase 4 — UI & Dashboard:** Tkinter control panel, FastAPI endpoints, React charts.
5. **Phase 5 — Polish:** Postmortem auto-rules, replay mode, stress testing, documentation.

---

## 11. Document Map

| Document | Purpose |
|----------|---------|
| `Problem Statement.md` | Functional requirements for all modules and success criteria. |
| `architecture.md` | System diagram, component breakdowns, data contracts, tech stack, and file structure. |
| `context.md` | *(This file)* Project vision, scope, constraints, risks, and development context. |

---

## 12. Glossary

| Term | Definition |
|------|------------|
| **Brain** | The core decision-making function that evaluates indicators and emits trade signals. |
| **EMA** | Exponential Moving Average — a trend-following indicator. |
| **BB** | Bollinger Bands — volatility bands placed above/below a moving average. |
| **RSI** | Relative Strength Index — momentum oscillator measuring speed/change of price movements. |
| **VWAP** | Volume Weighted Average Price — average price weighted by volume. |
| **SL / TP** | Stop-Loss / Take-Profit — predefined exit price levels. |
| **RR** | Risk-Reward ratio — potential profit divided by potential loss. |
| **RL** | Reinforcement Learning — learning via reward/penalty feedback. |
| **Postmortem** | Automated analysis of a losing trade to extract anti-patterns and generate new rules. |

