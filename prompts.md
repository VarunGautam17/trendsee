# Prompt Log: Trendsee

A chronological record of all user prompts that shaped this project.

---

## Prompt 1 — Initial Specification

**Date:** 2026-05-28  
**Outcome:** `Problem Statement.md`, `architecture.md`

### Full Text

> Create a Problem Statement.md basis:
> "Build a comprehensive Automated Trading Analysis and Reinforcement Learning Dashboard. The application needs to simulate an AI-driven trading system that visually analyzes charts and continuously learns from its own successes and failures
>
> Implement the following core features and modules:
> 1. Automated Screen Capture & Ingestion:
> Create a framework that simulates capturing a screenshot of a live trading screen every 1 minute
>
> 2. Visual Technical Analysis Engine:
> Design a processing interface that analyzes these 1-minute screenshots to identify key trading indicators. The system must specifically track and extract key traits such as EMAs (Exponential Moving Averages), trading patterns, trading volume, and VWAPs (Volume Weighted Average Price)
>
> 3. The 'Brain' (Decision-Making Function):
> Build a core logic function called the 'Brain'. This function should continuously evaluate the ingested screen data and autonomously trigger simulated trades whenever it detects a recognized trading pattern
>
> 4. Confidence Logging & Feedback Loop:
> Confidence Tracking: Every time the 'Brain' takes a trade, it must log its initial confidence level
>
> Reinforcement Learning: Implement a strict feedback loop. If a trade is profitable, the system should log it as a success to reinforce that pattern. If a trade is a loss, the system must log the failure and simulate a 'learning' process to analyze why the trade went wrong so it can adjust its future confidence
>
> 5. Backtesting & Performance Dashboard (1-Month View):
> Create an analytics dashboard designed to visualize the results of a 1-month backtesting period
>
> The UI should display which patterns were detected, the win/loss ratio of the 'Brain', and ultimately highlight the most accurate strategies so the user can easily see 'what works best'
> ."
>
> Also create a detailed architecture.md

---

## Prompt 2 — Reference Prompts Review

**Date:** 2026-05-28  
**Files Referenced:** `Prompt1.txt`, `Prompt2.txt`  
**Outcome:** Updated `architecture.md`, `Problem Statement.md`

### Full Text

> I have provided two files @[Prompt1.txt] & @[Prompt2.txt] for reference. Go through them & check if we are missing out on anything. Update the @[architecture.md] & @[Problem Statement.md] if you find anything better in these files

### Key Additions from Reference Prompts

The reference files introduced the following concepts that were merged into the project:

- **AI Prediction Layer** (`AILayer` / Gemini API with simulation fallback)
- **Bollinger Bands (BB) & RSI** as additional visual indicators
- **Execution Engine** with SL/TP/RR filtering
- **Last-5-trade context** in decision-making
- **Consecutive loss penalty** and confidence throttling
- **Postmortem system** with automatic rule generation from losing trades
- **Threaded orchestrator** (`TradingBot`) for safe concurrent operation
- **Tkinter live control panel** with Start/Stop/Manual Cycle
- **JSON file persistence** under `data/` directory
- **Thread-safety** as a first-class requirement
- **Single-file reference architecture** from Prompt2 (adapted to modular structure)

---

## Prompt 3 — Context Document

**Date:** 2026-05-28  
**Outcome:** `context.md`

### Full Text

> Create context.md

### Notes
User provided no additional specification. The assistant inferred scope, constraints, assumptions, success metrics, risks, and development workflow from the existing project documents (`Problem Statement.md`, `architecture.md`, and the reference prompts).

---

## Prompt 4 — Implementation Plan

**Date:** 2026-05-28  
**Files Referenced:** `architecture.md`, `context.md`, `Problem Statement.md`  
**Outcome:** `implementation.md`

### Full Text

> Create a phase wise implementation.md basis @[architecture.md] @[context.md] @[Problem Statement.md]

### Notes
The user requested a phased implementation roadmap. The assistant produced an 8-phase plan (0 through 7) mapped to the architecture components, with tasks, deliverables, and verification criteria for each phase.

---

## Prompt 5 — Edge Case Reference

**Date:** 2026-05-28  
**File Referenced:** `implementation.md`  
**Outcome:** `edge_case.md`

### Full Text

> Generate an edge case.md file for each phase so that while coding or implementing, this file can be used to refer to all the edge cases. @[implementation.md]

### Notes
The user requested a dedicated reference document for edge cases per phase. The assistant produced a comprehensive table covering all 8 phases plus cross-cutting concerns (thread safety, determinism, timezones, floating-point precision, config drift).

---

## Prompt 6 — Prompt Log Creation

**Date:** 2026-05-28  
**Outcome:** `prompts.md` (this file)

### Full Text

> Create a prompts.md file to keep a log of all the prompts I've provided

---

## How to Update This Log

When a new prompt is given:
1. Append a new section at the bottom with the next sequential number.
2. Record the date, outcome files, full text, and any relevant notes.
3. Update this "How to Update" section if the process changes.

