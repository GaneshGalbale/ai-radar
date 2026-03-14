"""
collectors/rss_collector.py
────────────────────────────
Fetches and parses RSS feeds using feedparser.

Returns a list of raw dicts per source, ready for the normalizer.
Tolerant to partial failures — one broken feed won't stop the pipeline.
"""

from __future__ import annotations

import time
from typing import Optional

import feedparser

from storage.models import SourceConfig
from utils.helpers import clean_html, parse_date_to_iso, truncate
from utils.logger import get_logger

logger = get_logger(__name__)

# feedparser user-agent to avoid blocks
USER_AGENT = "AIRadar/1.0 (AI news aggregator; +https://github.com/you/ai-radar)"


# ─────────────────────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────────────────────

def fetch_rss_source(source: SourceConfig, max_items: int = 10) -> list[dict]:
    """
    Fetch and parse a single RSS source.

    Returns a list of raw item dicts:
    {
        source_name, source_type, source_url,
        article_url, title, published_at,
        raw_summary, raw_content
    }
    """
    logger.info(f"[RSS] Fetching → {source.source_name} ({source.url})")

    try:
        feed = _fetch_feed(source.url)

        if feed.bozo and not feed.entries:
            raise ValueError(f"Feed parse error: {feed.bozo_exception}")

        items = []
        for entry in feed.entries[:max_items]:
            item = _parse_entry(entry, source)
            if item:
                items.append(item)

        logger.info(f"[RSS] {source.source_name} → {len(items)} items fetched")
        return items

    except Exception as e:
        logger.error(f"[RSS] Failed to fetch {source.source_name}: {e}")
        return []


# ─────────────────────────────────────────────────────────────
# Feed Fetching
# ─────────────────────────────────────────────────────────────

def _fetch_feed(url: str) -> feedparser.FeedParserDict:
    """Fetch a feed URL with timeout and user-agent."""
    return feedparser.parse(
        url,
        agent=USER_AGENT,
        request_headers={"Accept": "application/rss+xml, application/xml, text/xml"},
    )


# ─────────────────────────────────────────────────────────────
# Entry Parsing
# ─────────────────────────────────────────────────────────────

def _parse_entry(entry: feedparser.FeedParserDict, source: SourceConfig) -> Optional[dict]:
    """
    Extract a normalized raw dict from a single feedparser entry.
    Returns None if the entry lacks a title or link.
    """
    title = _get_field(entry, "title")
    link = _get_field(entry, "link")

    if not title or not link:
        return None

    # Summary: prefer content > summary > description
    raw_summary = None
    if hasattr(entry, "content") and entry.content:
        raw_summary = clean_html(entry.content[0].get("value", ""))
    if not raw_summary:
        raw_summary = clean_html(_get_field(entry, "summary"))
    if not raw_summary:
        raw_summary = clean_html(_get_field(entry, "description"))

    # Published date: try multiple feedparser date fields
    published_raw = (
        _get_field(entry, "published")
        or _get_field(entry, "updated")
        or _get_field(entry, "created")
    )
    published_at = parse_date_to_iso(published_raw)

    return {
        "source_name": source.source_name,
        "source_type": source.source_type,
        "source_url": source.url,
        "article_url": link.strip(),
        "title": title.strip(),
        "published_at": published_at,
        "raw_summary": truncate(raw_summary, 800),
        "raw_content": None,
    }


def _get_field(entry: feedparser.FeedParserDict, field: str) -> Optional[str]:
    """Safely get a string field from a feedparser entry."""
    value = getattr(entry, field, None)
    if value and isinstance(value, str):
        return value
    return None
