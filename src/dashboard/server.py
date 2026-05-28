"""Launch the FastAPI dashboard server.

Usage::

    python -m src.dashboard.server

Serves API on localhost:8000 with CORS enabled for the React dev server
on localhost:5173.
"""

from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.dashboard.api import router as dashboard_router
from src.utils.logger import get_logger

logger = get_logger("trendsee.dashboard.server")

app = FastAPI(title="Trendsee Dashboard API", version="1.0.0")

# CORS for React dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"message": "Trendsee Dashboard API", "docs": "/docs"}


def main() -> None:
    logger.info("Starting Trendsee Dashboard API on http://localhost:8000")
    uvicorn.run("src.dashboard.server:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
