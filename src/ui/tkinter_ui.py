"""Tkinter live control panel for Trendsee.

Features:
- Start / Stop / Manual Cycle buttons
- Live Log Panel (scrolling Text widget)
- Stats Panel (equity, open PnL, win rate, last trade, confidence scores)
- Status Bar (Idle / Running / Stopping)

Uses ``after()`` polling (200 ms) to pull items from the UISyncQueue
without blocking the main thread.
"""

from __future__ import annotations

import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import scrolledtext, ttk
from typing import Any

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from src.orchestrator.shutdown_handler import ShutdownHandler
from src.orchestrator.trading_bot import TradingBot
from src.utils.logger import get_logger

logger = get_logger("trendsee.ui")

_POLL_MS = 200


class TkinterUI:
    """Desktop GUI for real-time monitoring and manual control."""

    def __init__(
        self,
        bot: TradingBot,
        shutdown_handler: ShutdownHandler,
        title: str = "Trendsee Trading Bot",
    ) -> None:
        self.bot = bot
        self.shutdown_handler = shutdown_handler

        self.root = tk.Tk()
        self.root.title(title)
        self.root.geometry("960x700")
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Color theme (dark)
        self._bg = "#1A1A2E"
        self._fg = "#ECF0F1"
        self._accent = "#2ECC71"
        self._warn = "#E74C3C"
        self._info = "#3498DB"
        self.root.configure(bg=self._bg)

        self._build_ui()
        self._poll_queue()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        # Top frame: controls
        ctrl_frame = tk.Frame(self.root, bg=self._bg, padx=10, pady=10)
        ctrl_frame.pack(fill=tk.X)

        self.start_btn = tk.Button(
            ctrl_frame, text="Start", width=12,
            command=self._on_start, bg=self._accent, fg=self._bg,
            activebackground="#27AE60", font=("Segoe UI", 10, "bold"),
        )
        self.start_btn.pack(side=tk.LEFT, padx=(0, 8))

        self.stop_btn = tk.Button(
            ctrl_frame, text="Stop", width=12,
            command=self._on_stop, bg=self._warn, fg="white",
            activebackground="#C0392B", font=("Segoe UI", 10, "bold"),
        )
        self.stop_btn.pack(side=tk.LEFT, padx=(0, 8))
        self.stop_btn.config(state=tk.DISABLED)

        self.manual_btn = tk.Button(
            ctrl_frame, text="Manual Cycle", width=12,
            command=self._on_manual, bg=self._info, fg="white",
            activebackground="#2980B9", font=("Segoe UI", 10, "bold"),
        )
        self.manual_btn.pack(side=tk.LEFT, padx=(0, 8))

        # Status label
        self.status_label = tk.Label(
            ctrl_frame, text="Idle", font=("Segoe UI", 12, "bold"),
            bg=self._bg, fg="#95A5A6",
        )
        self.status_label.pack(side=tk.RIGHT)

        # Middle frame: stats + log (side by side or stacked)
        mid_frame = tk.Frame(self.root, bg=self._bg)
        mid_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # Stats panel (left)
        stats_frame = tk.LabelFrame(
            mid_frame, text="Stats", bg=self._bg, fg=self._fg,
            font=("Segoe UI", 10, "bold"), padx=8, pady=8,
        )
        stats_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))

        self._stat_labels: dict[str, tk.Label] = {}
        for key, text in [
            ("equity", "Equity: --"),
            ("cash", "Cash: --"),
            ("open_pnl", "Open PnL: --"),
            ("total_trades", "Total Trades: --"),
            ("win_rate", "Win Rate: --"),
            ("last_trade", "Last Trade: --"),
            ("sequence", "Tick: --"),
        ]:
            lbl = tk.Label(
                stats_frame, text=text, anchor=tk.W,
                bg=self._bg, fg=self._fg, font=("Consolas", 10),
            )
            lbl.pack(fill=tk.X, pady=2)
            self._stat_labels[key] = lbl

        # Confidence scores sub-frame
        conf_frame = tk.LabelFrame(
            stats_frame, text="Strategy Confidence", bg=self._bg,
            fg="#F1C40F", font=("Segoe UI", 9, "bold"), padx=4, pady=4,
        )
        conf_frame.pack(fill=tk.X, pady=(10, 0))
        self._conf_text = tk.Label(
            conf_frame, text="--", anchor=tk.W, justify=tk.LEFT,
            bg=self._bg, fg=self._fg, font=("Consolas", 9),
        )
        self._conf_text.pack(fill=tk.X)

        # Log panel (right)
        log_frame = tk.LabelFrame(
            mid_frame, text="Live Log", bg=self._bg, fg=self._fg,
            font=("Segoe UI", 10, "bold"), padx=4, pady=4,
        )
        log_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.log_text = scrolledtext.ScrolledText(
            log_frame, wrap=tk.WORD, state=tk.DISABLED,
            bg="#0F0F1A", fg=self._fg, insertbackground=self._fg,
            font=("Consolas", 9), padx=4, pady=4,
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # Bottom: status bar
        self.status_bar = tk.Label(
            self.root, text="Ready", bd=1, relief=tk.SUNKEN,
            anchor=tk.W, bg="#0F0F1A", fg="#95A5A6",
            font=("Segoe UI", 9),
        )
        self.status_bar.pack(side=tk.BOTTOM, fill=tk.X)

    # ------------------------------------------------------------------
    # Button handlers
    # ------------------------------------------------------------------

    def _on_start(self) -> None:
        if not self.bot.is_running():
            self.bot.start()
            self._set_status("Running", self._accent)
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
            self.status_bar.config(text="Worker running")
            logger.info("UI: Start pressed.")

    def _on_stop(self) -> None:
        if self.bot.is_running():
            self._set_status("Stopping...", self._warn)
            self.stop_btn.config(state=tk.DISABLED)
            self.root.after(100, self._finish_stop)
            logger.info("UI: Stop pressed.")

    def _finish_stop(self) -> None:
        self.bot.stop()
        self._set_status("Idle", "#95A5A6")
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.status_bar.config(text="Worker stopped")

    def _on_manual(self) -> None:
        if self.bot.is_running():
            self._append_log("WARN", "Cannot manual cycle while worker is running.")
            return
        self._append_log("INFO", "Manual cycle requested...")
        self._set_status("Manual Cycle", self._info)
        result = self.bot.manual_cycle()
        self._set_status("Idle", "#95A5A6")
        if result:
            self._append_log("INFO", f"Manual cycle result: {result}")
        else:
            self._append_log("INFO", "Manual cycle complete (no trade).")
        self.status_bar.config(text="Manual cycle complete")

    def _on_close(self) -> None:
        logger.info("UI: Window close requested.")
        self._on_stop()
        # Give stop a moment to join
        self.root.after(200, self._exit)

    def _exit(self) -> None:
        self.shutdown_handler.shutdown()
        self.root.destroy()
        sys.exit(0)

    # ------------------------------------------------------------------
    # Queue polling
    # ------------------------------------------------------------------

    def _poll_queue(self) -> None:
        """Drain the UI queue and update widgets."""
        items = self.bot.drain_ui_queue(timeout=0.01)
        for item in items:
            self._process_item(item)
        self.root.after(_POLL_MS, self._poll_queue)

    def _process_item(self, item: dict[str, Any]) -> None:
        msg_type = item.get("type", "log")
        if msg_type == "log":
            self._append_log(item.get("level", "INFO"), item.get("message", ""))
        elif msg_type == "stats":
            self._update_stats(item)

    def _append_log(self, level: str, message: str) -> None:
        tag = level.lower()
        color_map = {
            "error": self._warn,
            "warning": "#F39C12",
            "warn": "#F39C12",
            "info": self._fg,
            "debug": "#7F8C8D",
        }
        color = color_map.get(tag, self._fg)

        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{level}] {message}\n")
        self.log_text.tag_add(tag, "end-2l linestart", "end-2l lineend")
        self.log_text.tag_config(tag, foreground=color)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _update_stats(self, stats: dict[str, Any]) -> None:
        self._stat_labels["equity"].config(
            text=f"Equity: {stats.get('equity', 0.0):,.2f}",
            fg=self._accent if stats.get("equity", 0) >= 100_000 else self._warn,
        )
        self._stat_labels["cash"].config(text=f"Cash: {stats.get('cash', 0.0):,.2f}")
        self._stat_labels["open_pnl"].config(
            text=f"Open PnL: {stats.get('open_pnl', 0.0):,.2f}",
            fg=self._accent if stats.get("open_pnl", 0) >= 0 else self._warn,
        )
        self._stat_labels["total_trades"].config(
            text=f"Total Trades: {stats.get('total_trades', 0)}"
        )
        self._stat_labels["win_rate"].config(
            text=f"Win Rate: {stats.get('win_rate', 0.0):.1f}%"
        )

        last_trade = stats.get("last_trade")
        if last_trade:
            result = last_trade.get("result", "--")
            pnl = last_trade.get("pnl", 0.0)
            self._stat_labels["last_trade"].config(
                text=f"Last Trade: {result} {pnl:+,.2f}",
                fg=self._accent if result == "win" else self._warn,
            )
        else:
            self._stat_labels["last_trade"].config(text="Last Trade: --", fg=self._fg)

        self._stat_labels["sequence"].config(text=f"Tick: {stats.get('sequence', 0)}")

        conf = stats.get("confidence_scores", {})
        if conf:
            lines = "\n".join(f"  {k}: {v:.3f}" for k, v in conf.items())
            self._conf_text.config(text=lines)
        else:
            self._conf_text.config(text="--")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _set_status(self, text: str, color: str) -> None:
        self.status_label.config(text=text, fg=color)

    def run(self) -> None:
        logger.info("TkinterUI main loop starting.")
        self.root.mainloop()
