# Problem Statement: Automated Trading Analysis and Reinforcement Learning Dashboard

## Overview
Build a comprehensive Automated Trading Analysis and Reinforcement Learning Dashboard. The application simulates an AI-driven trading system that visually analyzes charts and continuously learns from its own successes and failures to improve decision-making over time.

---

## 1. Automated Screen Capture & Ingestion

### Objective
Create a framework that simulates capturing a screenshot of a live trading screen every 1 minute.

### Requirements
- Trigger a simulated screen capture at fixed 1-minute intervals.
- Ingest the captured image into the processing pipeline for analysis.
- Maintain a chronological buffer/queue of recent screenshots for backtesting and replay.
- Ensure the ingestion layer is decoupled from the analysis engine to allow independent scaling.

---

## 2. Visual Technical Analysis Engine

### Objective
Design a processing interface that analyzes 1-minute screenshots to identify key trading indicators.

### Required Indicators
- **EMAs (Exponential Moving Averages):** Detect and extract EMA lines (e.g., EMA 9, EMA 21, EMA 50) from the chart image.
- **Bollinger Bands (BB):** Detect upper, middle, and lower Bollinger Band boundaries.
- **RSI (Relative Strength Index):** Extract RSI values from any indicator panel present in the screenshot.
- **Trading Patterns:** Identify common patterns such as head & shoulders, double tops/bottoms, flags, pennants, support/resistance breaks, and candlestick formations.
- **Trading Volume:** Extract and parse volume bars or overlays visible on the chart.
- **VWAP (Volume Weighted Average Price):** Detect and read the VWAP line relative to price action.

### Requirements
- The engine must process each screenshot within the 1-minute window before the next capture arrives.
- Output a structured feature vector or JSON object representing the detected indicators for that timestamp.
- Log low-confidence extractions for future training data improvement.

---

## 2.5 AI Prediction Layer

### Objective
Integrate an external AI service (e.g., Gemini API) to predict market direction (LONG / SHORT / WAIT) based on the extracted indicator snapshot, with a deterministic simulation fallback when the service is unavailable.

### Requirements
- Submit the structured indicator snapshot to the AI layer for directional bias.
- Return a prediction label (`LONG`, `SHORT`, or `WAIT`) together with a rationale string.
- If the external API is unreachable or rate-limited, activate a built-in simulation fallback that mirrors the API contract.
- Cache recent predictions to avoid redundant API calls within a short window.

---

## 3. The 'Brain' (Decision-Making Function)

### Objective
Build a core logic function called the **'Brain'** that continuously evaluates ingested screen data and autonomously triggers simulated trades whenever it detects a recognized trading pattern.

### Requirements
- Accept the structured output from the Visual Technical Analysis Engine **and** the AI Prediction Layer.
- Maintain an internal state of open positions, available capital, and risk parameters.
- Evaluate a configurable set of trading rules/pattern matchers against the current indicator snapshot.
- Consider the **context of the last 5 trades** (wins/losses, recency) when scoring a new signal.
- Generate a simulated trade signal (BUY, SELL, or HOLD) with associated metadata:
  - Entry price (simulated)
  - Position size
  - Stop-loss (SL) and take-profit (TP) prices
  - Risk-reward (RR) ratio
  - Pattern detected
  - Timestamp
- Ensure the Brain is deterministic given the same inputs, or clearly log any stochastic decisions.
- Support pluggable strategies so that new rules can be added without rewriting core logic.

---

## 4. Confidence Logging & Feedback Loop

### 4.1 Confidence Tracking

Every time the Brain initiates a trade, it must log:
- The initial confidence level (0.0 – 1.0) associated with the pattern/strategy that triggered the trade.
- The full snapshot of indicators at the time of the decision.
- The pattern ID and strategy version.

### 4.2 Reinforcement Learning Feedback Loop

Implement a strict feedback loop with the following behavior:
- **Success:** If a trade closes profitably, log it as a success. Reinforce the triggering pattern by increasing its weight or confidence score.
- **Failure:** If a trade closes at a loss, log the failure. Simulate a 'learning' process that analyzes why the trade went wrong:
  - Compare the expected indicator behavior versus the actual outcome.
  - Adjust the future confidence threshold for that pattern.
  - Optionally flag the pattern for review if failure rate exceeds a configurable threshold.
- **Decay:** Apply a time-decay factor to older pattern weights so the system prioritizes recent market behavior.
- **Consecutive Loss Penalty:** If a strategy incurs N consecutive losses, temporarily reduce its maximum allowable confidence and flag it for review.
- **Postmortem & Auto-Rule Generation:** After a loss, run a postmortem analysis comparing expected versus actual indicator behavior. If a consistent anti-pattern is detected, automatically generate a new guard-rule and inject it into the Brain's strategy registry.

---

## 5. Backtesting & Performance Dashboard (1-Month View)

### Objective
Create an analytics dashboard designed to visualize the results of a 1-month backtesting period.

### Requirements
- **Live Control Panel (Tkinter):** Provide a desktop GUI with Start, Stop, Manual Cycle, live log stream, and a real-time stats panel.
- **Pattern Detection Log:** Display which patterns were detected, when, and how often.
- **Win/Loss Ratio:** Show the Brain's aggregate win/loss ratio over the 1-month window.
- **Strategy Rankings:** Highlight the most accurate strategies so the user can easily see "what works best."
  - Sort strategies by net profitability, win rate, and Sharpe-like risk-adjusted metric.
- **Equity Curve:** Visualize simulated account balance over the 1-month period.
- **Trade History Table:** Allow drill-down into individual trades, including entry/exit, PnL, confidence at entry, and pattern ID.
- **Filter & Search:** Enable filtering by date range, pattern type, and confidence threshold.
- **Responsive Web View:** The backtesting dashboard must be accessible on standard desktop browsers.

---

## Constraints & Assumptions
- The system operates in a simulated environment; no real capital or live exchange connectivity is required.
- Screenshots may be synthetic/generated charts if live data is unavailable during development.
- All timestamps are assumed to be in UTC.
- The 1-month backtesting view uses a rolling window or a fixed historical batch, configurable at startup.
- All runtime modules must be **thread-safe** to allow the trading loop, UI, and I/O to run concurrently without crashes.
- All persistent state (trades, learning data, pattern DB, rules) must be saved as JSON files under a `data/` directory for portability.

---

## Success Criteria
- The system captures and ingests a chart image every minute without backlog.
- The Visual Technical Analysis Engine extracts EMA, BB, RSI, volume, VWAP, and at least three distinct pattern types.
- The AI Prediction Layer returns a directional bias (LONG / SHORT / WAIT) with a confidence score and rationale.
- The Brain autonomously fires simulated trades on pattern recognition, incorporating the AI bias and recent trade context.
- Every trade is logged with an initial confidence score, stop-loss, take-profit, and risk-reward ratio.
- The feedback loop measurably adjusts pattern confidence after each closed trade, penalizes consecutive losses, and generates new guard-rules from postmortems.
- The Tkinter live control panel and the web backtesting dashboard both render without errors.
