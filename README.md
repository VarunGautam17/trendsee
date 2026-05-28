# Trendsee — Automated Trading Analysis & RL Dashboard

Trendsee is a modular, AI-driven trading analysis system that simulates visual chart analysis, makes trading decisions, and continuously learns from outcomes via reinforcement learning. It features a live Tkinter control panel and a web dashboard for backtesting analytics.

## Architecture

```
┌───────────────────┐     ┌───────────────────────┐     ┌──────────────────────┐
│  Screen Capture   │────▶│  Visual Technical     │────▶│  AI Layer            │
│  & Ingestion      │     │  Analysis Engine      │     │  (Gemini / Fallback) │
└───────────────────┘     └───────────────────────┘     └──────────┬───────────┘
                                                                    │
                                                                    ▼
┌───────────────────┐     ┌───────────────────────┐     ┌──────────────────────┐
│       Brain       │◄────│   Execution Engine    │◄────│   Trade Simulator    │
│  (Decision Core)  │     │  (SL / TP / RR Filter)│     │  (PnL & Outcome)     │
└───────────────────┘     └───────────────────────┘     └──────────┬───────────┘
        │                                                           │
        ▼                                                           ▼
┌───────────────────┐     ┌───────────────────────┐     ┌──────────────────────┐
│  Tkinter Live UI  │     │  Confidence Logging & │◄────│   Postmortem System  │
│  (Control Panel)  │     │  RL Feedback Loop     │     │  (Auto-Rule Gen)     │
└───────────────────┘     └───────────────────────┘     └──────────────────────┘
                                    │
                                    ▼
┌───────────────────┐     ┌───────────────────────┐
│  Backtesting &    │◄────│   Threaded Orchestrator│
│  Dashboard        │     │   (TradingBot)         │
│  (1-Month View)   │     └───────────────────────┘
└───────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.10+
- Node.js 18+ (for the web dashboard frontend only)

### Installation

1. **Clone the repository**
   ```bash
   cd Trendsee
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate   # Windows
   # or
   source .venv/bin/activate  # macOS / Linux
   ```

3. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment variables**
   ```bash
   copy .env.example .env
   ```
   Edit `.env` and set your API keys and preferences.

5. **Run the Tkinter control panel (default)**
   ```bash
   python src/main.py
   ```

6. **Run the web dashboard (optional)**
   ```bash
   # Terminal 1 — API server
   python src/dashboard/server.py

   # Terminal 2 — React frontend
   cd src/dashboard/frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173` in your browser.

## Configuration

All runtime settings live in `.env`:

| Variable | Default | Description |
|---|---|---|
| `AI_API_KEY` | — | Gemini (or compatible) API key |
| `AI_MODEL_NAME` | `gemini-pro` | Model name for the AI layer |
| `TICK_INTERVAL_SECONDS` | `60` | Production tick interval |
| `DEV_MODE_TICK_INTERVAL` | `10` | Development tick interval |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `DATA_DIR` | `./data` | Base directory for persistence |
| `MAX_OPEN_POSITIONS` | `1` | Max concurrent positions |
| `DAILY_TRADE_CAP` | `10` | Max trades per day |
| `MAX_DRAWDOWN_PERCENT` | `15.0` | Kill-switch drawdown threshold |
| `MIN_RISK_REWARD` | `1.5` | Minimum R:R for signals |
| `PERCENT_RISK_PER_TRADE` | `1.0` | Risk % per trade |
| `RL_ALPHA` | `0.1` | RL learning rate |
| `CONFIDENCE_DECAY` | `0.999` | Confidence decay factor |
| `CONSECUTIVE_LOSS_THRESHOLD` | `3` | Throttle strategy after N losses |
| `POSTMORTEM_RULE_COOLDOWN_MINUTES` | `60` | Cooldown for auto-rule generation |

## Running Tests

```bash
# All tests
python -m pytest tests/ -v

# Individual phase test suites
python tests/test_analysis_pipeline.py
python tests/test_trade_lifecycle.py
python tests/test_ai_layer.py
python tests/test_feedback_loop.py
python tests/test_tkinter_ui.py
python tests/test_dashboard_api.py

# End-to-end integration (accelerated 24h simulation)
python scripts/run_integration.py

# Stress tests
python scripts/stress_test.py

# Performance profiling
python scripts/profile_pipeline.py
```

## Project Structure

```
Trendsee/
├── .env.example              # Environment configuration template
├── .gitignore
├── README.md
├── requirements.txt          # Python dependencies
├── implementation.md          # Phase-wise implementation plan
├── architecture.md            # System architecture & data contracts
├── Problem Statement.md       # Problem specification
├── context.md                 # Success metrics & context
├── scripts/
│   ├── seed_trades.py         # Generate synthetic trade data
│   ├── run_integration.py     # 24h accelerated integration test
│   ├── stress_test.py         # Stress / load tests
│   └── profile_pipeline.py    # cProfile analysis pipeline
├── data/                      # Persistence (JSON / JSONL)
│   ├── trades/                # Decision & outcome logs
│   ├── patterns/              # Pattern DB & confidence scores
│   ├── synthetic_charts/      # Generated chart images
│   └── logs/                  # Application logs
├── src/
│   ├── main.py                # Entry point (Tkinter default)
│   ├── ingestion/             # Chart capture & scheduling
│   ├── analysis/              # Visual feature extraction
│   ├── ai_layer/              # AI prediction + fallback + cache
│   ├── brain/                 # Decision core (Brain)
│   ├── execution/             # SL/TP/RR filter, sizing
│   ├── simulator/             # Trade lifecycle & PnL
│   ├── feedback/              # RL loop, confidence, loss guard, postmortem
│   ├── orchestrator/          # Worker thread, TradingBot, shutdown handler
│   ├── ui/                    # Tkinter live control panel
│   ├── dashboard/             # FastAPI backend + React frontend
│   └── utils/                 # Logging, JSON helpers, config
└── tests/
    ├── test_analysis_pipeline.py
    ├── test_trade_lifecycle.py
    ├── test_ai_layer.py
    ├── test_feedback_loop.py
    ├── test_tkinter_ui.py
    └── test_dashboard_api.py
```

## Key Features

- **Visual Technical Analysis** — Extracts EMA, Bollinger Bands, RSI, VWAP, volume, and chart patterns from synthetic screenshots.
- **AI Prediction Layer** — Gemini API integration with a deterministic fallback engine and LRU+TTL prediction cache.
- **Brain Decision Core** — Pluggable strategy registry with risk management, execution filtering, and simulated trade lifecycle.
- **Reinforcement Learning** — Per-strategy confidence scoring with exponential moving average updates, consecutive loss guarding, and dynamic auto-rule generation from postmortem analysis.
- **Live Tkinter UI** — Real-time control panel with start/stop/manual cycle, live log, stats panel, and status bar.
- **Web Dashboard** — FastAPI backend serving trade summaries, equity curves, strategy rankings, and pattern heatmaps. React frontend with Recharts visualizations.

## Development Workflow

1. Make changes in `src/`.
2. Run relevant test suite.
3. Run `python scripts/run_integration.py` for full-system validation.
4. Update `README.md` if user-facing behavior changes.

## License

MIT
