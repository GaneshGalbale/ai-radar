"""
processing/normalizer.py
─────────────────────────
Converts raw dicts from RSS and webpage collectors into
NormalizedItem objects with a consistent schema.

Every downstream module (deduplicator, categorizer, scorer)
works exclusively with NormalizedItem.
"""

from __future__ import annotations

from typing import Optional
from storage.models import NormalizedItem, SourceConfig
from utils.logger import get_logger

logger = get_logger(__name__)


def normalize_items(
    raw_items: list[dict],
    source: SourceConfig,
) -> list[NormalizedItem]:
    """
    Convert a list of raw collector dicts into NormalizedItem objects.

    Filters out items with no title or article_url.
    Assigns default_category from the source config.
    """
    normalized = []

    for raw in raw_items:
        item = _build_item(raw, source)
        if item:
            normalized.append(item)

    logger.debug(
        f"[Normalizer] {source.source_name} → "
        f"{len(raw_items)} raw → {len(normalized)} normalized"
    )
    return normalized


def _build_item(raw: dict, source: SourceConfig) -> Optional[NormalizedItem]:
    """Build a single NormalizedItem from a raw dict. Returns None if invalid."""
    title = raw.get("title", "").strip()
    article_url = raw.get("article_url", "").strip()

    if not title:
        return None
    if not article_url:
        article_url = source.url

    try:
        return NormalizedItem(
            source_name=raw.get("source_name") or source.source_name,
            source_type=raw.get("source_type") or source.source_type,
            source_url=raw.get("source_url") or source.url,
            article_url=article_url,
            title=title,
            published_at=raw.get("published_at"),
            raw_summary=raw.get("raw_summary"),
            raw_content=raw.get("raw_content"),
            category=source.default_category,
        )
    except Exception as e:
        logger.warning(f"[Normalizer] Failed to build item '{title}': {e}")
        return None
