# Edge Cases Reference: Trendsee

Use this file during implementation to proactively handle known edge cases in each phase.

---

## Phase 0: Foundation & Setup

| Edge Case | Module | Mitigation |
|-----------|--------|------------|
| **Concurrent JSON writes corrupt file** | `json_persistence.py` | Use atomic temp-file + `os.replace()`. Lock with `threading.Lock` per file path. |
| **Target directory does not exist** | `json_persistence.py` | Auto-create parent directories with `Path.mkdir(parents=True, exist_ok=True)` before writing. |
| **Disk full during write** | `json_persistence.py` | Catch `OSError`, log error, and retry once after 500ms. Retain in-memory buffer as fallback. |
| **Invalid / malformed JSON on read** | `json_persistence.py` | Catch `json.JSONDecodeError`, log corrupted file path, and return a deep-copy default object. |
| **Logger ring buffer overflow** | `logger.py` | Cap in-memory ring buffer at 1000 lines (configurable). Oldest lines auto-evicted. |
| **Logger called from non-UI thread crashes Tkinter** | `logger.py` | Use `queue.Queue` to marshal log lines to the main/UI thread. Never call Tkinter widgets directly from worker threads. |
| **`KeyboardInterrupt` during file write** | `main.py` | Register `atexit` and signal handlers that flush buffers and close file descriptors before exit. |
| **`requirements.txt` version conflicts** | setup | Pin minimum versions, not exact, for standard libraries; pin exact for AI/SDK packages. Document known conflicts in `README.md`. |
| **Windows vs. POSIX path handling** | All | Always use `pathlib.Path` — never hardcode `/` or `\\`. |

---

## Phase 1: Ingestion & Visual Analysis Pipeline

| Edge Case | Module | Mitigation |
|-----------|--------|------------|
| **Synthetic chart generator produces zero/negative prices** | `capture_adapter.py` | Clamp OHLC values to `> 0`. Reject tick if generation fails and retry with new random seed. |
| **Matplotlib backend unavailable (headless server)** | `capture_adapter.py` | Force `matplotlib.use('Agg')` before any figure creation. |
| **Image queue overflows between ticks** | `ingestion_queue.py` | Set `maxsize`. If full, drop oldest unprocessed image and log a warning. |
| **Buffer manager memory exhaustion** | `buffer_manager.py` | Hard-cap buffer at 1440 images. Evict oldest with LRU semantics. Store evicted metadata to disk if needed. |
| **OpenCV cannot read image (corrupt file)** | `preprocessor.py` | Verify `image is not None` after `cv2.imread()`. If `None`, log error and skip tick. |
| **Hough transform detects zero lines** | `line_detector.py` | If no lines found, return `None` for that indicator and flag `extraction_confidence = 0.0`. Brain should treat missing EMA as weak signal. |
| **Bollinger Bands are extremely narrow (all values ~equal)** | `band_detector.py` | If `bb_upper − bb_lower < epsilon`, skip BB-based filters. Log low-confidence extraction. |
| **RSI value outside valid range [0, 100]** | `band_detector.py` | Clamp to `[0, 100]`. If parsing fails entirely, set `rsi_14 = 50` (neutral) and mark low confidence. |
| **Volume bar height is zero or unreadable** | `volume_parser.py` | Return `volume = 0` with confidence `0.0`. Do not divide by volume later. |
| **Pattern recognizer returns conflicting patterns** | `pattern_recognizer.py` | Both patterns can coexist in `patterns_detected[]`. Let `SignalAggregator` resolve conflicts downstream. |
| **Feature encoder receives missing keys** | `feature_encoder.py` | Fill missing indicator keys with neutral defaults (`ema = price`, `rsi = 50`, `volume = 0`). Append `_missing: true` flag. |
| **Analysis pipeline exceeds tick interval** | All analysis | Track elapsed time per tick. If > 80% of interval, skip non-critical sub-modules (e.g., skip `PatternRecognizer` and rely on EMA only). |

---

## Phase 2: Brain, Execution Engine & Trade Simulator

| Edge Case | Module | Mitigation |
|-----------|--------|------------|
| **Strategy `evaluate()` raises exception** | `strategy_registry.py` | Wrap each strategy call in `try/except`. On exception, log traceback, return `HOLD`, and disable that strategy for 10 ticks. |
| **Duplicate strategy IDs loaded** | `strategy_registry.py` | Deduplicate at load time. Log warning and keep the first occurrence. |
| **All strategies return conflicting signals with identical confidence** | `signal_aggregator.py` | Break ties with a deterministic rule (e.g., alphabetical strategy ID order). Log tie event. |
| **Portfolio equity is zero or negative** | `context_store.py` | Halt all new trades. Emit critical log. Set `equity = max(equity, 0)`. |
| **Risk manager divide-by-zero (zero ATR)** | `sltp_allocator.py` | If ATR == 0, fallback to fixed percentage: SL = entry × 0.98, TP = entry × 1.04. |
| **SL price is above entry for a LONG trade** | `sltp_allocator.py` | Validate `SL < entry < TP` for LONG. If violated, reject signal and log error. |
| **Filter chain rejects every signal** | `filter_chain.py` | Log rejection reason per signal. If rejection rate > 95% over 20 ticks, alert user that filters are too strict. |
| **Position ledger receives open-trade while another is still open** | `position_ledger.py` | Reject new open. Log warning. Do not overwrite active position. |
| **Trade simulator price gaps past both SL and TP** | `exit_engine.py` | In one tick, check SL first then TP. Whichever is closer to entry wins. Log "gap event." |
| **Simulator price goes negative** | `exit_engine.py` | Clamp price to `max(price, 0.01)`. Log anomaly. |
| **PnL calculator with zero position size** | `pnl_calculator.py` | If `position_size == 0`, set `pnl = 0`, `result = "neutral"`, skip RL update. |
| **Max drawdown guard triggers mid-trade** | `risk_manager.py` | Close all open positions immediately at current market price. Lock new trades until manual reset. |
| **Daily trade cap reached** | `risk_manager.py` | Override all signals to `HOLD` until UTC midnight reset. Log "daily cap hit." |

---

## Phase 3: AI Prediction Layer

| Edge Case | Module | Mitigation |
|-----------|--------|------------|
| **API key missing or malformed** | `api_client.py` | Check `os.getenv("AI_API_KEY")` at startup. If missing, print warning and force fallback mode. |
| **API request times out** | `api_client.py` | Set socket timeout = 5s. On `TimeoutError`, return fallback prediction and log "API timeout." |
| **API rate limit exceeded (429)** | `api_client.py` | Backoff: wait 60s, then activate fallback mode for next 10 ticks. Log rate-limit event. |
| **API returns malformed JSON** | `api_client.py` | Wrap response parsing in `try/except`. On failure, parse with regex fallback or default to `WAIT`. |
| **API returns prediction outside {LONG, SHORT, WAIT}** | `api_client.py` | Normalize via lowercase mapping. Unrecognized values map to `WAIT` with confidence `0.0`. |
| **Network disconnects mid-request** | `api_client.py` | Catch `ConnectionError`, `SSLError`. Return fallback immediately. |
| **Cache key collision (different inputs hash to same key)** | `prediction_cache.py` | Use `hashlib.sha256(json.dumps(indicators, sort_keys=True))` instead of `hash()`. |
| **Cache stores stale prediction after market regime shift** | `prediction_cache.py` | Enforce TTL = 60s. Never serve predictions older than TTL. |
| **Concurrent API calls exhaust rate limit** | `api_client.py` | Use `threading.Semaphore(value=1)` to serialize API calls. Queue subsequent requests. |
| **Prompt exceeds API token limit** | `prompt_builder.py` | Truncate or summarize indicator list. Keep only top 6 most relevant indicators. |

---

## Phase 4: Learning, Feedback Loop & Postmortem

| Edge Case | Module | Mitigation |
|-----------|--------|------------|
| **Confidence score becomes NaN or Inf** | `confidence_scorer.py` | After every update, assert `0.0 <= score <= 1.0`. If NaN/Inf, reset to `0.5` and log critical error. |
| **Alpha too aggressive (confidence overshoots)** | `rl_updater.py` | Cap `alpha <= 0.3`. Clamp updated confidence to `[0.0, 1.0]`. |
| **Dividing by zero in win-rate calculation** | `confidence_scorer.py` | If `total_trades == 0`, return `win_rate = 0.0`. |
| **Consecutive loss guard N = 0 or negative** | `consecutive_loss_guard.py` | Validate config at startup. If `N < 2`, set `N = 3` and log config override. |
| **Postmortem triggered on first-ever trade (no history)** | `postmortem_system.py` | Skip analysis if `trade_history_length < 5`. Log "insufficient history." |
| **Auto-generated rule has syntax error** | `postmortem_system.py` | Validate generated code with `compile()` before writing to disk. If invalid, discard and log. |
| **JSON log file grows unbounded** | `decision_log.py` / `outcome_log.py` | Rotate files at 10MB. Archive old logs to `data/trades/archive/`. |
| **Pattern DB has negative win/loss counts** | `pattern_db.py` | Validate on load. If negative, reset to zero and log corruption warning. |
| **RL updater receives extreme reward values** | `rl_updater.py` | Clamp reward to `[-1, +1]` before applying update. |
| **Infinite rule generation loop** | `postmortem_system.py` | Rate-limit: max 1 new rule per strategy per hour. Deduplicate by rule hash. |
| **Confidence decay drives all strategies to flatline** | `confidence_scorer.py` | Ensure `decay_factor >= 0.99` per tick. If all confidence < 0.1, trigger "system reset" alert. |

---

## Phase 5: Live Tkinter Control Panel

| Edge Case | Module | Mitigation |
|-----------|--------|------------|
| **Tkinter unavailable (headless server / no display)** | `tkinter_ui.py` | Catch `ImportError` / `TclError` at startup. Fall back to CLI-only mode with print logs. |
| **UI thread freezes during heavy tick** | `tkinter_ui.py` | Never run analysis in the main Tkinter thread. Use `UISyncQueue` + `after()` polling only. |
| **UISyncQueue overflows** | `worker_thread.py` | If `qsize() > 500`, skip non-critical updates (e.g., skip intermediate stats, keep only logs). |
| **Start button clicked while already running** | `tkinter_ui.py` | Disable Start button when state == RUNNING. Ignore duplicate clicks. |
| **Stop button clicked while idle** | `tkinter_ui.py` | Ignore if state != RUNNING. No-op with a brief status flash. |
| **Manual Cycle triggered during auto tick** | `tkinter_ui.py` | Queue manual cycle as next tick. Do not interrupt the current in-flight tick. |
| **Window closed (X button) during file write** | `shutdown_handler.py` | Intercept `WM_DELETE_WINDOW`. Trigger graceful stop. Wait max 3s for write completion. |
| **UI displays stale stats after rapid trades** | `tkinter_ui.py` | Update stats panel atomically from a single dict snapshot pushed by worker. Do not accumulate partial updates. |
| **Thread join hangs indefinitely** | `trading_bot.py` | Use `thread.join(timeout=5.0)`. If timeout, log warning and force-set running flag to False. |
| **OS-specific Tkinter color/theme issues** | `tkinter_ui.py` | Use ttk widgets with system-default themes. Avoid hardcoded color hex codes. |

---

## Phase 6: Web Dashboard & Backtesting API

| Edge Case | Module | Mitigation |
|-----------|--------|------------|
| **CORS blocked by browser** | `api.py` | Explicitly allow `localhost:5173` in FastAPI `CORSMiddleware`. Document this for dev. |
| **API returns empty dataset (no trades yet)** | `api.py` | Return HTTP 200 with empty arrays and `meta: { count: 0 }`. Frontend must handle gracefully. |
| **Date range filter with `start > end`** | `api.py` | Validate query params. Return HTTP 400 with descriptive error message. |
| **Large trade list causes API timeout** | `api.py` | Paginate with `limit`/`offset`. Default limit = 100, max = 1000. |
| **Division by zero in Sharpe-like metric** | `analytics_engine.py` | If `std_dev_pnl == 0`, return `sharpe = 0.0` (no risk = no ratio). |
| **Equity curve has gaps (missing timestamps)** | `analytics_engine.py` | Forward-fill missing equity values. Mark gaps with `interpolated: true` flag. |
| **Frontend requests non-existent endpoint** | Frontend | Implement global 404 handler showing a friendly error page. |
| **FastAPI port already in use** | `server.py` | Allow `PORT` env var override. If default port taken, log suggestion and exit. |
| **Concurrent dashboard users read same JSON files** | `json_persistence.py` | File-level read lock (`threading.Lock`) is sufficient for dev. For production, migrate to SQLite. |
| **Analytics engine recomputes while file is being written** | `analytics_engine.py` | Cache results for 60s. Do not re-read raw files on every API request. |

---

## Phase 7: Integration, Stress Testing & Polish

| Edge Case | Module | Mitigation |
|-----------|--------|------------|
| **Memory leak during 24h accelerated simulation** | All | Profile with `tracemalloc`. Common culprits: unclosed matplotlib figures, unbounded caches, circular references. |
| **Zombie threads after Stop** | `trading_bot.py` | Verify `threading.enumerate()` after stop. Any surviving worker beyond 5s is logged as zombie. |
| **JSON corruption after SIGKILL / power loss** | `json_persistence.py` | Atomic writes minimize window. For critical files, write to `.bak` before overwrite. |
| **Profiling overhead skews latency numbers** | Tests | Run profiling in a separate process. Do not profile the same run used for latency benchmarks. |
| **Test flakiness due to timing / race conditions** | Tests | Avoid `time.sleep()` in tests. Use `threading.Event` or `queue.get(timeout=...)` for synchronization. |
| **`data/` directory committed to git** | VCS | `.gitignore` must exclude `data/*` except `.gitkeep`. Document this explicitly. |
| **Disk space runs out during long simulation** | All | Pre-flight check: require 500MB free. Monitor disk usage every 1000 ticks. Halt if < 100MB. |
| **Signal interrupt (`Ctrl+C`) during critical section** | `shutdown_handler.py` | Defer signal handling during atomic writes. Use a `critical_section` flag. |
| **Concurrent UI + Dashboard access to same data files** | All | Both UI and dashboard read through `json_persistence.py`, which already holds a read lock. Ensure no write starvation. |
| **README becomes outdated after refactors** | Docs | Add a CI check (or manual checklist in Phase 7) that verifies every CLI command in README still works. |

---

## Cross-Cutting Edge Cases

These apply to multiple phases and should be kept in mind throughout the build:

| Concern | Mitigation Strategy |
|---------|---------------------|
| **Thread Safety** | Every shared mutable state must be protected by `threading.Lock` or isolated to a single owner thread. Prefer message-passing (`queue.Queue`) over shared memory. |
| **Determinism in Tests** | Seed `random` and `numpy.random` at the start of every test. Log the seed on failure for reproduction. |
| **Timezones** | Store all timestamps as UTC (`datetime.utcnow()` or `datetime.now(timezone.utc)`). Convert to local time only at display layer. |
| **Floating-Point Precision** | Round all monetary values to 2 decimal places before persistence. Never compare floats with `==`; use `math.isclose()`. |
| **Config Drift** | Centralize all tunable parameters in `config.json` or `src/config.py`. No magic numbers in module code. |

