"""
utils/helpers.py
─────────────────
Shared utility functions for the AI Radar pipeline.
"""

from __future__ import annotations

import re
import time
import unicodedata
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from functools import wraps
from typing import Any, Callable, Optional
from pathlib import Path
import yaml

from utils.logger import get_logger

logger = get_logger(__name__)


# ─────────────────────────────────────────────────────────────
# Config Loading
# ─────────────────────────────────────────────────────────────

def load_sources_config(path: Optional[str] = None) -> dict:
    """Load sources.yaml and return parsed dict."""
    config_path = Path(path) if path else Path(__file__).parent.parent / "config" / "sources.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


# ─────────────────────────────────────────────────────────────
# Date Normalization
# ─────────────────────────────────────────────────────────────

def parse_date_to_iso(raw_date: Optional[str]) -> Optional[str]:
    """
    Try multiple formats to convert a raw date string to ISO 8601.
    Returns None if parsing fails.
    """
    if not raw_date:
        return None

    raw_date = raw_date.strip()

    # Already ISO-ish
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(raw_date, fmt)
            return dt.isoformat()
        except ValueError:
            pass

    # Common blog formats: "Feb 17, 2026" or "February 17, 2026"
    for fmt in ("%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y"):
        try:
            dt = datetime.strptime(raw_date, fmt)
            return dt.replace(tzinfo=timezone.utc).isoformat()
        except ValueError:
            pass

    # RFC 2822 (common in RSS)
    try:
        dt = parsedate_to_datetime(raw_date)
        return dt.isoformat()
    except Exception:
        pass

    # Fallback: strip timezone suffix and try again
    try:
        cleaned = re.sub(r"\s+[A-Z]{2,4}$", "", raw_date)
        dt = datetime.strptime(cleaned, "%a, %d %b %Y %H:%M:%S")
        return dt.replace(tzinfo=timezone.utc).isoformat()
    except Exception:
        pass

    logger.debug(f"Could not parse date: {raw_date}")
    return None


def is_within_days(iso_date: Optional[str], days: int) -> bool:
    """Return True if the ISO date string is within the last N days."""
    if not iso_date:
        # Changed from True to False: prioritize freshness over completeness
        # if a date cannot be extracted.
        return False

    try:
        dt = datetime.fromisoformat(iso_date.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        
        delta = now - dt
        return delta.days <= days and delta.total_seconds() >= 0
    except Exception:
        return False


# ─────────────────────────────────────────────────────────────
# Text Normalization
# ─────────────────────────────────────────────────────────────

def normalize_title(title: str) -> str:
    """Lowercase, strip punctuation, collapse whitespace for dedup comparison."""
    title = unicodedata.normalize("NFKD", title)
    title = title.lower()
    title = re.sub(r"[^\w\s]", "", title)
    title = re.sub(r"\s+", " ", title).strip()
    return title


def clean_html(raw: Optional[str]) -> Optional[str]:
    """Strip HTML tags from a string."""
    if not raw:
        return None
    cleaned = re.sub(r"<[^>]+>", " ", raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned if cleaned else None


def truncate(text: Optional[str], max_chars: int = 500) -> Optional[str]:
    """Truncate a string to max_chars, appending ellipsis if needed."""
    if not text:
        return None
    return text[:max_chars] + "…" if len(text) > max_chars else text


# ─────────────────────────────────────────────────────────────
# Retry Decorator
# ─────────────────────────────────────────────────────────────

def retry(max_attempts: int = 3, delay: float = 2.0, exceptions: tuple = (Exception,)):
    """Simple retry decorator with exponential backoff."""
    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs) -> Any:
            last_exc: Optional[Exception] = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except exceptions as e:
                    last_exc = e
                    wait = delay * (2 ** (attempt - 1))
                    logger.warning(
                        f"{fn.__name__} attempt {attempt}/{max_attempts} failed: {e}. "
                        f"Retrying in {wait:.1f}s..."
                    )
                    time.sleep(wait)
            raise last_exc
        return wrapper
    return decorator


# ─────────────────────────────────────────────────────────────
# Run ID Generator
# ─────────────────────────────────────────────────────────────

def generate_run_id() -> str:
    """Generate a timestamp-based unique run ID."""
    return datetime.utcnow().strftime("run_%Y%m%d_%H%M%S")
