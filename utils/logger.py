"""
utils/logger.py
───────────────
Centralized logging setup for AI Radar.
- Colored console output for readability
- File logging to outputs/ai_radar.log
- Per-module named loggers
"""

import logging
import sys
from pathlib import Path

LOG_DIR = Path(__file__).parent.parent / "outputs"
LOG_FILE = LOG_DIR / "ai_radar.log"

# ANSI color codes for console
COLORS = {
    "DEBUG":    "\033[36m",   # Cyan
    "INFO":     "\033[32m",   # Green
    "WARNING":  "\033[33m",   # Yellow
    "ERROR":    "\033[31m",   # Red
    "CRITICAL": "\033[35m",   # Magenta
    "RESET":    "\033[0m",
}


class ColorFormatter(logging.Formatter):
    FMT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    DATE_FMT = "%H:%M:%S"

    def format(self, record: logging.LogRecord) -> str:
        color = COLORS.get(record.levelname, COLORS["RESET"])
        reset = COLORS["RESET"]
        formatter = logging.Formatter(
            f"{color}{self.FMT}{reset}", datefmt=self.DATE_FMT
        )
        return formatter.format(record)


def setup_logging(level: int = logging.INFO) -> None:
    """Call once at startup from main.py."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(level)

    if root.handlers:
        root.handlers.clear()

    # Console handler with color
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(ColorFormatter())
    root.addHandler(console)

    # File handler without color
    file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    file_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root.addHandler(file_handler)

    # Suppress noisy third-party loggers
    for noisy in ("httpx", "httpcore", "urllib3", "scrapegraphai"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger. Call at the top of each module."""
    return logging.getLogger(name)
