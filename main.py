"""
main.py
────────
AI Radar — Main Pipeline Entry Point

Runs the full collection → processing → summarization → reporting pipeline.

Usage:
  python main.py                                    # Full run, brief
  python main.py --days 7                           # Look back 7 days
  python main.py --mode slide                       # Slide deck output
  python main.py --mode radar                       # One-page radar
  python main.py --mode all                         # All three formats
  python main.py --dry-run                          # Fetch + normalize only, no LLM
  python main.py --sources rss                      # Only RSS sources
  python main.py --sources web                      # Only webpage sources
  python main.py --no-fuzzy                         # Disable fuzzy dedup
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

# Load .env before any module that needs env vars
load_dotenv()

from utils.logger import setup_logging, get_logger
from utils.helpers import load_sources_config, generate_run_id, is_within_days
from storage.models import (
    SourceConfig, SourceType, NormalizedItem, ScoredItem,
    SummarizedItem, TrendAnalysis, PipelineRun, SourceLog
)
from storage import database
from collectors.rss_collector import fetch_rss_source
from collectors.webpage_collector import fetch_webpage_source
from processing.normalizer import normalize_items
from processing.deduplicator import deduplicate
from processing.categorizer import categorize_items
from processing.scorer import score_items
from summarization.summarizer import summarize_items
from summarization.trend_analyzer import analyze_trends
from reporting.brief import generate_brief
from reporting.slide_formatter import generate_slide_deck
from reporting.radar_formatter import generate_radar_page

logger = get_logger(__name__)


# ─────────────────────────────────────────────────────────────
# CLI Argument Parsing
# ─────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="ai-radar",
        description="AI Radar — Intelligence pipeline",
    )
    parser.add_argument(
        "--days", type=int, default=4,
        help="How many days back to look for updates (default: 4)"
    )
    parser.add_argument(
        "--mode", choices=["brief", "slide", "radar", "all"],
        default="brief",
        help="Output format to generate (default: brief)"
    )
    parser.add_argument(
        "--sources", choices=["all", "rss", "web"],
        default="all",
        help="Which source types to collect from (default: all)"
    )
    parser.add_argument(
        "--min-score", type=float, default=5.0,
        help="Minimum score for items included in the brief (default: 5.0)"
    )
    parser.add_argument(
        "--top-n", type=int, default=10,
        help="Max items to include in brief (default: 10)"
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Fetch and normalize only — skip LLM calls and report generation"
    )
    parser.add_argument(
        "--no-fuzzy", action="store_true",
        help="Disable fuzzy title matching in deduplication"
    )
    parser.add_argument(
        "--output-dir", type=str, default=None,
        help="Directory for output files (default: ./outputs)"
    )
    parser.add_argument(
        "--config", type=str, default=None,
        help="Path to sources.yaml (default: config/sources.yaml)"
    )
    parser.add_argument(
        "--verbose", action="store_true",
        help="Enable DEBUG-level logging"
    )
    return parser.parse_args()


# ─────────────────────────────────────────────────────────────
# Pipeline Steps
# ─────────────────────────────────────────────────────────────

def load_sources(config: dict, source_filter: str) -> list[SourceConfig]:
    """Parse and filter sources from config."""
    sources = []
    for s in config.get("sources", []):
        if not s.get("enabled", True):
            continue
        if source_filter == "rss" and s["source_type"] != "rss":
            continue
        if source_filter == "web" and s["source_type"] != "webpage":
            continue
        sources.append(SourceConfig(**s))

    logger.info(f"[Pipeline] Loaded {len(sources)} enabled sources (filter: {source_filter})")
    return sources


def collect_all(
    sources: list[SourceConfig],
    run_id: str,
    max_items: int,
) -> tuple[list[NormalizedItem], list[SourceLog]]:
    """
    Collect from all sources. Tolerant to individual failures.
    Returns (all_normalized_items, source_logs).
    """
    all_items: list[NormalizedItem] = []
    logs: list[SourceLog] = []

    for source in sources:
        t_start = time.time()
        try:
            if source.source_type == SourceType.RSS:
                raw_items = fetch_rss_source(source, max_items=max_items)
            else:
                raw_items = fetch_webpage_source(source, max_items=max_items)

            normalized = normalize_items(raw_items, source)
            all_items.extend(normalized)

            logs.append(SourceLog(
                run_id=run_id,
                source_name=source.source_name,
                source_type=source.source_type,
                success=True,
                items_fetched=len(normalized),
                duration_seconds=round(time.time() - t_start, 2),
            ))

        except Exception as e:
            logger.error(f"[Pipeline] Source '{source.source_name}' failed: {e}")
            logs.append(SourceLog(
                run_id=run_id,
                source_name=source.source_name,
                source_type=source.source_type,
                success=False,
                error_message=str(e),
                duration_seconds=round(time.time() - t_start, 2),
            ))

    logger.info(f"[Pipeline] Collection complete → {len(all_items)} total items")
    return all_items, logs


def filter_by_date(items: list[NormalizedItem], days: int) -> list[NormalizedItem]:
    """Keep only items published within the last N days."""
    filtered = [i for i in items if is_within_days(i.published_at, days)]
    logger.info(f"[Pipeline] Date filter ({days}d): {len(items)} → {len(filtered)} items")
    return filtered


# ─────────────────────────────────────────────────────────────
# Main Pipeline
# ─────────────────────────────────────────────────────────────

def run_pipeline(args: argparse.Namespace) -> None:
    run_id = generate_run_id()
    started_at = datetime.now(timezone.utc).isoformat()

    logger.info(f"{'='*60}")
    logger.info(f"AI Radar — Pipeline Starting")
    logger.info(f"Run ID: {run_id} | Mode: {args.mode} | Days: {args.days}")
    logger.info(f"{'='*60}")

    # ── Init DB ──────────────────────────────────────────────
    database.init_db()

    # ── Load config ──────────────────────────────────────────
    config = load_sources_config(args.config)
    settings = config.get("settings", {})
    max_items = settings.get("max_items_per_source", 10)

    sources = load_sources(config, args.sources)
    if not sources:
        logger.error("No sources loaded. Check config/sources.yaml")
        sys.exit(1)

    # ── Step 1–2: Collect ────────────────────────────────────
    all_items, source_logs = collect_all(sources, run_id, max_items)

    # ── Step 2b: Date filter ─────────────────────────────────
    all_items = filter_by_date(all_items, args.days)

    # ── Step 3: Dedup ────────────────────────────────────────
    seen_hashes = database.get_existing_hash_ids(days=args.days + 3)
    unique_items = deduplicate(
        all_items,
        seen_hash_ids=seen_hashes,
        use_fuzzy=not args.no_fuzzy,
    )

    # ── Step 4: Categorize ───────────────────────────────────
    categorized = categorize_items(unique_items)

    # ── Step 5: Score ────────────────────────────────────────
    scored = score_items(categorized)

    if args.dry_run:
        logger.info("[Pipeline] --dry-run: Stopping before LLM calls.")
        _print_dry_run_summary(scored)
        return

    # ── Step 6: Summarize (top N only) ───────────────────────
    summarize_top = min(args.top_n + 5, len(scored))  # Extra buffer for skip
    summarized = summarize_items(scored, top_n=summarize_top)

    # ── Step 7: Trend analysis ───────────────────────────────
    trend = analyze_trends(summarized, days=args.days)

    # ── Step 8: Watchlist ────────────────────────────────────
    watchlist_raw = database.get_watchlist_items(
        run_id=run_id,
        min_score=3.0,
        max_score=args.min_score,
        limit=5,
    )
    # Also include medium-scored items from this run not in brief
    in_brief_ids = {i.hash_id for i in summarized if i.summarized}
    watchlist_from_run = [
        i for i in scored
        if 3.0 <= i.total_score < args.min_score
        and i.hash_id not in in_brief_ids
    ][:5]
    watchlist_dicts = watchlist_raw or [w.model_dump() for w in watchlist_from_run]

    # ── Step 9: Save to DB ───────────────────────────────────
    brief_item_ids = {i.hash_id for i in summarized[:args.top_n] if i.summarized}
    for item in summarized:
        database.upsert_item(
            item,
            run_id=run_id,
            included_in_brief=(item.hash_id in brief_item_ids),
        )

    for log in source_logs:
        database.save_source_log(log)

    # ── Step 10: Generate reports ────────────────────────────
    output_paths = []
    brief_items = [i for i in summarized if i.summarized][:args.top_n]

    if args.mode in ("brief", "all"):
        path = generate_brief(
            brief_items, trend, watchlist_dicts,
            run_id=run_id, days=args.days,
            output_dir=args.output_dir,
        )
        output_paths.append(path)

    if args.mode in ("slide", "all"):
        path = generate_slide_deck(
            brief_items, run_id=run_id, output_dir=args.output_dir
        )
        output_paths.append(path)

    if args.mode in ("radar", "all"):
        path = generate_radar_page(
            brief_items, trend, watchlist_dicts,
            run_id=run_id, output_dir=args.output_dir,
        )
        output_paths.append(path)

    # ── Save pipeline run record ─────────────────────────────
    ok_sources = [l.source_name for l in source_logs if l.success]
    failed_sources = [l.source_name for l in source_logs if not l.success]

    run_record = PipelineRun(
        run_id=run_id,
        started_at=started_at,
        completed_at=datetime.now(timezone.utc).isoformat(),
        mode=args.mode,
        days_lookback=args.days,
        total_fetched=len(all_items),
        total_after_dedup=len(unique_items),
        total_scored=len(scored),
        total_in_brief=len(brief_items),
        sources_ok=ok_sources,
        sources_failed=failed_sources,
        output_path=output_paths[0] if output_paths else None,
    )
    database.save_pipeline_run(run_record)

    # ── Summary ──────────────────────────────────────────────
    logger.info(f"{'='*60}")
    logger.info(f"Pipeline Complete — Run ID: {run_id}")
    logger.info(f"  Fetched:    {len(all_items)}")
    logger.info(f"  After dedup:{len(unique_items)}")
    logger.info(f"  Scored:     {len(scored)}")
    logger.info(f"  In brief:   {len(brief_items)}")
    logger.info(f"  Sources OK: {len(ok_sources)} | Failed: {len(failed_sources)}")
    if failed_sources:
        logger.warning(f"  Failed sources: {', '.join(failed_sources)}")
    for p in output_paths:
        logger.info(f"  Output: {p}")
    logger.info(f"{'='*60}")


def _print_dry_run_summary(scored: list[ScoredItem]) -> None:
    print(f"\n{'='*60}")
    print(f"DRY RUN — Top 10 scored items:")
    print(f"{'='*60}")
    for item in scored[:10]:
        print(f"[{item.total_score:.1f}] {item.title[:70]}")
        print(f"       {item.source_name} | {item.category}")
        print()


# ─────────────────────────────────────────────────────────────
# Entry Point
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    args = parse_args()

    import logging
    setup_logging(level=logging.DEBUG if args.verbose else logging.INFO)

    try:
        run_pipeline(args)
    except KeyboardInterrupt:
        logger.info("Pipeline interrupted by user.")
        sys.exit(0)
    except Exception as e:
        logger.exception(f"Pipeline failed with unexpected error: {e}")
        sys.exit(1)
