"""
email/ratings_db.py
-------------------
Stores and retrieves newsletter ratings in the existing SQLite database.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "outputs" / "ai_radar.db"


def init_ratings_table() -> None:
    """Create the newsletter_ratings table if it doesn't exist."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS newsletter_ratings (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            brief_id    TEXT NOT NULL,
            score       INTEGER NOT NULL,
            rated_at    TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def save_rating(brief_id: str, score: int) -> None:
    init_ratings_table()
    conn = sqlite3.connect(str(DB_PATH))
    conn.execute(
        "INSERT INTO newsletter_ratings (brief_id, score, rated_at) VALUES (?, ?, ?)",
        (brief_id, int(score), datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    conn.close()


def get_ratings(brief_id: str | None = None) -> list[dict]:
    """Fetch ratings, optionally filtered by brief_id."""
    init_ratings_table()
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    if brief_id:
        rows = conn.execute(
            "SELECT * FROM newsletter_ratings WHERE brief_id = ? ORDER BY rated_at DESC",
            (brief_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM newsletter_ratings ORDER BY rated_at DESC"
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_avg_rating(brief_id: str) -> float | None:
    init_ratings_table()
    conn = sqlite3.connect(str(DB_PATH))
    row = conn.execute(
        "SELECT AVG(score) FROM newsletter_ratings WHERE brief_id = ?",
        (brief_id,),
    ).fetchone()
    conn.close()
    val = row[0] if row else None
    return round(val, 1) if val is not None else None
