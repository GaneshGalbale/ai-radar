"""
collectors/webpage_collector.py
────────────────────────────────
Fetches structured updates from webpages using ScrapeGraphAI's
SmartScraperGraph with Mistral as the LLM backbone.

Flow:
  URL + prompt → SmartScraperGraph (fetches page + Mistral extraction)
              → structured JSON → list of raw item dicts

Each source can supply a custom extraction_hint for more accurate results.
"""

from __future__ import annotations

import os
import time
from typing import Optional

from storage.models import SourceConfig
from utils.helpers import parse_date_to_iso, truncate
from utils.logger import get_logger

logger = get_logger(__name__)

# Default delay between webpage scrapes to respect rate limits (Mistral has strict free tier limits)
SCRAPE_DELAY_SECONDS = float(os.getenv("SCRAPE_DELAY_SECONDS", "8.0"))

# Default extraction prompt — sources can override via extraction_hint
DEFAULT_EXTRACTION_PROMPT = """
Extract the latest important AI, product, or research announcements from this page.
Focus only on meaningful updates, launches, model releases, and key news items.
Ignore navigation menus, footer links, cookie banners, ads, and promotional boilerplate.
For each item return:
  - title: headline of the announcement
  - date: publication date if visible (any format)
  - url: link to the full article if available
  - summary: 2-3 sentence description of what was announced
Return the result as a JSON list of objects with keys: title, date, url, summary.
Return only the JSON, no extra text.
"""


# ─────────────────────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────────────────────

def fetch_webpage_source(source: SourceConfig, max_items: int = 10) -> list[dict]:
    """
    Scrape a webpage source using SmartScraperGraph + Mistral.

    Returns a list of raw item dicts:
    {
        source_name, source_type, source_url,
        article_url, title, published_at,
        raw_summary, raw_content
    }
    """
    logger.info(f"[WEB] Scraping → {source.source_name} ({source.url})")

    try:
        result = _run_smart_scraper(source)
        items = _parse_scraper_result(result, source, max_items)
        logger.info(f"[WEB] {source.source_name} → {len(items)} items extracted")
        return items

    except Exception as e:
        logger.error(f"[WEB] Failed to scrape {source.source_name}: {e}")
        return []

    finally:
        # Respect rate limits between consecutive scrapes
        time.sleep(SCRAPE_DELAY_SECONDS)


# ─────────────────────────────────────────────────────────────
# SmartScraperGraph Execution
# ─────────────────────────────────────────────────────────────

def _run_smart_scraper(source: SourceConfig) -> list | dict | None:
    """
    Initialize and run SmartScraperGraph for a given source.
    Uses Mistral as the LLM backend (free tier compatible).
    """
    from scrapegraphai.graphs import SmartScraperGraph
    from langchain_core.rate_limiters import InMemoryRateLimiter

    mistral_api_key = os.getenv("MISTRAL_API_KEY")
    if not mistral_api_key:
        raise EnvironmentError(
            "MISTRAL_API_KEY not set. Add it to your .env file."
        )

    prompt = source.extraction_hint or DEFAULT_EXTRACTION_PROMPT

    # Mistral Free Tier has a strict 1 request / second limit.
    # ScrapeGraphAI may send multiple chunks concurrently, so we must hard limit it.
    rate_limiter = InMemoryRateLimiter(
        requests_per_second=0.5, # 1 request every 2 seconds
        check_every_n_seconds=0.1,
        max_bucket_size=1,
    )

    from langchain_mistralai import ChatMistralAI
    
    llm_instance = ChatMistralAI(
        model="mistral-small-latest",
        api_key=mistral_api_key,
        max_retries=5,
        rate_limiter=rate_limiter,
    )

    graph_config = {
        "llm": {
            "model_instance": llm_instance,
            "model_tokens": 128000,
        },
        "verbose": False,
        "headless": True,
    }

    scraper = SmartScraperGraph(
        prompt=prompt,
        source=source.url,
        config=graph_config,
    )

    return scraper.run()


# ─────────────────────────────────────────────────────────────
# Result Parsing
# ─────────────────────────────────────────────────────────────

def _parse_scraper_result(
    result: list | dict | None,
    source: SourceConfig,
    max_items: int,
) -> list[dict]:
    """
    Normalize SmartScraperGraph output into raw item dicts.

    SmartScraperGraph can return:
    - A list of dicts (ideal)
    - A dict with a key containing the list
    - None / unexpected types
    """
    if not result:
        return []

    # Unwrap if result is a dict wrapping a list
    if isinstance(result, dict):
        # Try common wrapper keys
        for key in ("items", "articles", "posts", "results", "news", "content"):
            if key in result and isinstance(result[key], list):
                result = result[key]
                break
        else:
            # Single item dict — wrap it
            result = [result]

    if not isinstance(result, list):
        logger.warning(f"[WEB] Unexpected result type from {source.source_name}: {type(result)}")
        return []

    items = []
    for entry in result[:max_items]:
        if not isinstance(entry, dict):
            continue

        title = _safe_str(entry.get("title"))
        if not title:
            continue

        article_url = _safe_str(entry.get("url") or entry.get("link")) or source.url
        raw_summary = _safe_str(entry.get("summary") or entry.get("content") or entry.get("description"))
        date_raw = _safe_str(entry.get("date") or entry.get("published") or entry.get("published_at"))

        items.append({
            "source_name": source.source_name,
            "source_type": source.source_type,
            "source_url": source.url,
            "article_url": article_url.strip(),
            "title": title.strip(),
            "published_at": parse_date_to_iso(date_raw),
            "raw_summary": truncate(raw_summary, 800),
            "raw_content": None,
        })

    return items


def _safe_str(value) -> Optional[str]:
    """Safely convert a value to string, returning None if empty."""
    if value is None:
        return None
    s = str(value).strip()
    return s if s else None
