"""
storage/database.py
────────────────────
SQLite persistence layer for AI Radar.

Handles:
- Storing normalized / scored / summarized items
- Dedup checks (by hash_id)
- Querying items by date range or run_id
- Pipeline run tracking
- Source health logs
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from typing import Generator, Optional

from storage.models import NormalizedItem, ScoredItem, SummarizedItem, PipelineRun, SourceLog
from utils.logger import get_logger

logger = get_logger(__name__)

DB_PATH = Path(__file__).parent.parent / "outputs" / "ai_radar.db"


# ─────────────────────────────────────────────────────────────
# Connection Manager
# ─────────────────────────────────────────────────────────────

@contextmanager
def get_connection() -> Generator[sqlite3.Connection, None, None]:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ─────────────────────────────────────────────────────────────
# Schema Initialization
# ─────────────────────────────────────────────────────────────

def init_db() -> None:
    """Create all tables if they don't exist."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS items (
                hash_id         TEXT PRIMARY KEY,
                run_id          TEXT,
                source_name     TEXT,
                source_type     TEXT,
                source_url      TEXT,
                article_url     TEXT,
                title           TEXT,
                published_at    TEXT,
                raw_summary     TEXT,
                raw_content     TEXT,
                category        TEXT,
                tags            TEXT,
                fetched_at      TEXT,
                novelty_score   REAL DEFAULT 0,
                strategic_score REAL DEFAULT 0,
                business_score  REAL DEFAULT 0,
                credibility_score REAL DEFAULT 0,
                total_score     REAL DEFAULT 0,
                score_reason    TEXT,
                brief_title     TEXT,
                what_happened   TEXT,
                why_it_matters  TEXT,
                takeaway TEXT,
                summarized      INTEGER DEFAULT 0,
                included_in_brief INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS pipeline_runs (
                run_id          TEXT PRIMARY KEY,
                started_at      TEXT,
                completed_at    TEXT,
                mode            TEXT,
                days_lookback   INTEGER,
                total_fetched   INTEGER DEFAULT 0,
                total_after_dedup INTEGER DEFAULT 0,
                total_scored    INTEGER DEFAULT 0,
                total_in_brief  INTEGER DEFAULT 0,
                sources_ok      TEXT,
                sources_failed  TEXT,
                output_path     TEXT
            );

            CREATE TABLE IF NOT EXISTS source_logs (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id          TEXT,
                source_name     TEXT,
                source_type     TEXT,
                success         INTEGER,
                items_fetched   INTEGER DEFAULT 0,
                error_message   TEXT,
                duration_seconds REAL DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_items_fetched_at ON items(fetched_at);
            CREATE INDEX IF NOT EXISTS idx_items_run_id ON items(run_id);
            CREATE INDEX IF NOT EXISTS idx_items_total_score ON items(total_score);
        """)
    logger.info(f"Database initialized at {DB_PATH}")


# ─────────────────────────────────────────────────────────────
# Item Operations
# ─────────────────────────────────────────────────────────────

def item_exists(hash_id: str) -> bool:
    """Check if an item with this hash already exists in the DB."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM items WHERE hash_id = ?", (hash_id,)
        ).fetchone()
        return row is not None


def upsert_item(item: SummarizedItem, run_id: str, included_in_brief: bool = False) -> None:
    """Insert or update a fully processed item."""
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO items (
                hash_id, run_id, source_name, source_type, source_url,
                article_url, title, published_at, raw_summary, raw_content,
                category, tags, fetched_at, novelty_score, strategic_score,
                business_score, credibility_score, total_score, score_reason,
                brief_title, what_happened, why_it_matters, takeaway,
                summarized, included_in_brief
            ) VALUES (
                :hash_id, :run_id, :source_name, :source_type, :source_url,
                :article_url, :title, :published_at, :raw_summary, :raw_content,
                :category, :tags, :fetched_at, :novelty_score, :strategic_score,
                :business_score, :credibility_score, :total_score, :score_reason,
                :brief_title, :what_happened, :why_it_matters, :takeaway,
                :summarized, :included_in_brief
            )
            ON CONFLICT(hash_id) DO UPDATE SET
                total_score       = excluded.total_score,
                brief_title       = excluded.brief_title,
                what_happened     = excluded.what_happened,
                why_it_matters    = excluded.why_it_matters,
                takeaway          = excluded.takeaway,
                summarized        = excluded.summarized,
                included_in_brief = excluded.included_in_brief
        """, {
            **item.model_dump(),
            "tags": json.dumps(item.tags),
            "run_id": run_id,
            "summarized": int(item.summarized),
            "included_in_brief": int(included_in_brief),
        })


def get_items_for_brief(run_id: str, min_score: float = 5.0, limit: int = 10) -> list[dict]:
    """Fetch top-scored summarized items for a given run."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM items
            WHERE run_id = ? AND total_score >= ? AND summarized = 1
            ORDER BY total_score DESC
            LIMIT ?
        """, (run_id, min_score, limit)).fetchall()
        return [dict(r) for r in rows]


def get_watchlist_items(run_id: str, min_score: float = 3.0, max_score: float = 5.0, limit: int = 5) -> list[dict]:
    """Fetch medium-scored items for the watchlist section."""
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT * FROM items
            WHERE run_id = ? AND total_score >= ? AND total_score < ?
            ORDER BY total_score DESC
            LIMIT ?
        """, (run_id, min_score, max_score, limit)).fetchall()
        return [dict(r) for r in rows]


def get_existing_hash_ids(days: int = 7) -> set[str]:
    """Return hash_ids seen in the last N days (for dedup)."""
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT hash_id FROM items WHERE fetched_at >= ?", (cutoff,)
        ).fetchall()
        return {r["hash_id"] for r in rows}


# ─────────────────────────────────────────────────────────────
# Pipeline Run Operations
# ─────────────────────────────────────────────────────────────

def save_pipeline_run(run: PipelineRun) -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO pipeline_runs (
                run_id, started_at, completed_at, mode, days_lookback,
                total_fetched, total_after_dedup, total_scored,
                total_in_brief, sources_ok, sources_failed, output_path
            ) VALUES (
                :run_id, :started_at, :completed_at, :mode, :days_lookback,
                :total_fetched, :total_after_dedup, :total_scored,
                :total_in_brief, :sources_ok, :sources_failed, :output_path
            )
        """, {
            **run.model_dump(),
            "sources_ok": json.dumps(run.sources_ok),
            "sources_failed": json.dumps(run.sources_failed),
        })


def save_source_log(log: SourceLog) -> None:
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO source_logs (
                run_id, source_name, source_type,
                success, items_fetched, error_message, duration_seconds
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            log.run_id, log.source_name, log.source_type,
            int(log.success), log.items_fetched,
            log.error_message, log.duration_seconds,
        ))
