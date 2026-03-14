"""
processing/deduplicator.py
───────────────────────────
Removes duplicate items from the normalized item list.

Three-stage dedup:
  1. Exact URL match
  2. Normalized title match (lowercased, punctuation stripped)
  3. Fuzzy title similarity (optional, threshold-based)

Also cross-checks against items already seen in the database
to avoid reprocessing articles from prior runs.

Designed for easy upgrade: swap rapidfuzz for a semantic
similarity model later without changing the interface.
"""

from __future__ import annotations

from storage.models import NormalizedItem
from utils.helpers import normalize_title
from utils.logger import get_logger

logger = get_logger(__name__)

# Fuzzy match threshold: titles with similarity >= this are considered duplicates
FUZZY_THRESHOLD = 88  # out of 100


def deduplicate(
    items: list[NormalizedItem],
    seen_hash_ids: set[str] | None = None,
    use_fuzzy: bool = True,
) -> list[NormalizedItem]:
    """
    Remove duplicates from a list of NormalizedItem objects.

    Args:
        items:          The list to deduplicate.
        seen_hash_ids:  Hash IDs already in the DB (cross-run dedup).
        use_fuzzy:      Whether to apply fuzzy title matching.

    Returns:
        Deduplicated list, preserving first-seen order.
    """
    seen_hash_ids = seen_hash_ids or set()
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    title_index: list[str] = []   # For fuzzy comparison

    unique: list[NormalizedItem] = []
    dropped = 0

    for item in items:

        # Stage 1: Cross-run hash dedup (already in DB)
        if item.hash_id in seen_hash_ids:
            logger.debug(f"[Dedup] Hash seen in DB, skipping: {item.title[:60]}")
            dropped += 1
            continue

        # Stage 2: Exact URL dedup (within this run)
        url_key = item.article_url.lower().rstrip("/")
        if url_key in seen_urls:
            logger.debug(f"[Dedup] Duplicate URL, skipping: {item.title[:60]}")
            dropped += 1
            continue

        # Stage 3: Exact normalized title dedup
        norm_title = normalize_title(item.title)
        if norm_title in seen_titles:
            logger.debug(f"[Dedup] Duplicate title, skipping: {item.title[:60]}")
            dropped += 1
            continue

        # Stage 4: Fuzzy title matching (optional)
        if use_fuzzy and _is_fuzzy_duplicate(norm_title, title_index):
            logger.debug(f"[Dedup] Fuzzy duplicate, skipping: {item.title[:60]}")
            dropped += 1
            continue

        # Item is unique — register it
        seen_hash_ids.add(item.hash_id)
        seen_urls.add(url_key)
        seen_titles.add(norm_title)
        title_index.append(norm_title)
        unique.append(item)

    logger.info(
        f"[Dedup] {len(items)} items in → {len(unique)} unique "
        f"({dropped} duplicates removed)"
    )
    return unique


def _is_fuzzy_duplicate(title: str, existing_titles: list[str]) -> bool:
    """
    Check if `title` is too similar to any title already accepted.
    Uses rapidfuzz if available, falls back to difflib.
    """
    if not existing_titles:
        return False

    try:
        from rapidfuzz import fuzz
        for existing in existing_titles:
            if fuzz.token_sort_ratio(title, existing) >= FUZZY_THRESHOLD:
                return True
        return False

    except ImportError:
        # Fallback: difflib SequenceMatcher
        from difflib import SequenceMatcher
        threshold = FUZZY_THRESHOLD / 100.0
        for existing in existing_titles:
            ratio = SequenceMatcher(None, title, existing).ratio()
            if ratio >= threshold:
                return True
        return False
