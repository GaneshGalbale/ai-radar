"""
reporting/founder_brief.py
───────────────────────────
Generates the primary founder-ready brief in Markdown.

Structure:
  1. Header + date range + "This Week's Signal" (2-sentence opening)
  2. Top updates grouped by category (with editorial one-liner per category)
  3. Trend Synthesis (opinionated bullets + overall insight)
  4. Watchlist (medium-scored items worth monitoring)
  5. Run metadata footer

Output quality rules:
  - Every item passes the "why should the founder care?" test
  - Category headers carry a one-line editorial point of view
  - Watchlist surfaces the "almost made it" items
  - Readable in under 5 minutes
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from storage.models import SummarizedItem, TrendAnalysis, Category
from utils.logger import get_logger

logger = get_logger(__name__)

# ─────────────────────────────────────────────────────────────
# Category Editorial One-liners
# Gives each section a point of view, not just a label
# ─────────────────────────────────────────────────────────────

CATEGORY_EDITORIALS: dict[str, str] = {
    Category.AI_MODELS: (
        "Frontier model capabilities keep compressing into cheaper tiers — "
        "what cost $20/month last year is today's free tier."
    ),
    Category.AI_AGENTS: (
        "Agents are moving from demos to real workflows — "
        "the gap between capability and reliability is the current battleground."
    ),
    Category.RAG_INFRA: (
        "Retrieval and orchestration infrastructure is maturing fast — "
        "developers now have production-grade options, not just research toolkits."
    ),
    Category.VIDEO_GEN: (
        "Video generation quality is improving rapidly — "
        "production use cases are becoming plausible, not just experimental."
    ),
    Category.IMAGE_GEN: (
        "Image generation is shifting from novelty to workflow tool — "
        "creative and marketing teams are the primary buyers now."
    ),
    Category.OPEN_SOURCE: (
        "Open-source models are closing the gap with closed frontier models — "
        "self-hosting is becoming a credible alternative for cost-sensitive teams."
    ),
    Category.INDUSTRY_NEWS: (
        "Capital and consolidation are accelerating — "
        "the window for differentiated positioning is narrowing."
    ),
    Category.GEO: (
        "Visibility in AI-generated answers is the new SEO — "
        "early movers in GEO will have structural advantages."
    ),
}

DEFAULT_EDITORIAL = "Key developments worth tracking in this space."

# Category display order in the brief
CATEGORY_ORDER = [
    Category.AI_MODELS,
    Category.AI_AGENTS,
    Category.RAG_INFRA,
    Category.VIDEO_GEN,
    Category.IMAGE_GEN,
    Category.OPEN_SOURCE,
    Category.INDUSTRY_NEWS,
    Category.GEO,
    Category.UNCATEGORIZED,
]


# ─────────────────────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────────────────────

def generate_brief(
    items: list[SummarizedItem],
    trend: TrendAnalysis,
    watchlist: list[dict],
    run_id: str,
    days: int = 4,
    output_dir: Optional[str] = None,
) -> str:
    """
    Generate a brief markdown file.
    Returns the path to the saved file.
    """
    output_path = _resolve_output_path(run_id, output_dir)

    lines = []
    _add_header(lines, days)
    _add_opening_signal(lines, trend)
    _add_top_updates(lines, items)
    _add_trend_section(lines, trend)
    _add_watchlist(lines, watchlist)
    _add_footer(lines, run_id, items)

    content = "\n".join(lines)
    output_path.write_text(content, encoding="utf-8")
    logger.info(f"[Brief] Brief saved → {output_path}")
    return str(output_path)


# ─────────────────────────────────────────────────────────────
# Section Builders
# ─────────────────────────────────────────────────────────────

def _add_header(lines: list, days: int) -> None:
    now = datetime.now(timezone.utc)
    date_str = now.strftime("%B %d, %Y")
    lines += [
        "# 🤖 AI Radar — Brief",
        "",
        f"**Date:** {date_str}  ",
        f"**Coverage:** Last {days} days  ",
        f"**Format:** High-signal updates only — readable in under 5 minutes",
        "",
        "---",
        "",
    ]


def _add_opening_signal(lines: list, trend: TrendAnalysis) -> None:
    """2-sentence opening that frames everything that follows."""
    lines += [
        "## 📡 This Week's Signal",
        "",
        f"> {trend.overall_insight}",
        "",
        "---",
        "",
    ]


def _add_top_updates(lines: list, items: list[SummarizedItem]) -> None:
    """Group top summarized items by category with editorial headers."""
    summarized = [i for i in items if i.summarized]

    if not summarized:
        lines += ["*No summarized updates available for this period.*", ""]
        return

    lines += ["## 📋 Top Updates", ""]

    # Group by category
    by_category: dict[str, list[SummarizedItem]] = defaultdict(list)
    for item in summarized:
        by_category[item.category].append(item)

    # Render in priority order
    rendered_categories = set()
    for cat in CATEGORY_ORDER:
        if cat in by_category:
            _render_category_section(lines, cat, by_category[cat])
            rendered_categories.add(cat)

    # Catch any uncovered categories
    for cat, cat_items in by_category.items():
        if cat not in rendered_categories:
            _render_category_section(lines, cat, cat_items)


def _render_category_section(
    lines: list,
    category: str,
    items: list[SummarizedItem],
) -> None:
    editorial = CATEGORY_EDITORIALS.get(category, DEFAULT_EDITORIAL)
    lines += [
        f"### {_category_emoji(category)} {category}",
        f"*{editorial}*",
        "",
    ]

    for item in items:
        _render_item(lines, item)

    lines.append("")


def _render_item(lines: list, item: SummarizedItem) -> None:
    title = item.brief_title or item.title
    url = item.article_url
    source = item.source_name
    score = f"{item.total_score:.1f}/10"

    lines += [
        f"#### [{title}]({url})",
        f"*Source: {source} · Score: {score}*",
        "",
    ]

    if item.what_happened:
        lines += [f"**What Happened:** {item.what_happened}", ""]

    if item.why_it_matters:
        lines += [f"**Why It Matters:** {item.why_it_matters}", ""]

    if item.takeaway:
        lines += [f"**Takeaway:** {item.takeaway}", ""]

    lines += ["---", ""]


def _add_trend_section(lines: list, trend: TrendAnalysis) -> None:
    lines += [
        "## 📈 Trend Synthesis",
        "",
        "Key patterns across this period's updates:",
        "",
    ]

    for bullet in trend.trend_bullets:
        lines.append(f"- {bullet}")

    lines += [
        "",
        f"**Overall Insight:** {trend.overall_insight}",
        "",
        "---",
        "",
    ]


def _add_watchlist(lines: list, watchlist: list[dict]) -> None:
    if not watchlist:
        return

    lines += [
        "## 👀 Watchlist",
        "*Items that didn't make the top brief but are worth monitoring. "
        "These may become more significant in the next 30–60 days.*",
        "",
    ]

    for item in watchlist:
        title = item.get("brief_title") or item.get("title", "Untitled")
        url = item.get("article_url", "#")
        source = item.get("source_name", "")
        category = item.get("category", "")
        score = item.get("total_score", 0)
        lines.append(
            f"- **[{title}]({url})** — {source} | {category} *(score: {score:.1f})*"
        )

    lines += ["", "---", ""]


def _add_footer(lines: list, run_id: str, items: list[SummarizedItem]) -> None:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    total = len(items)
    in_brief = sum(1 for i in items if i.summarized)
    sources = list({i.source_name for i in items})

    lines += [
        "## 🛠 Pipeline Metadata",
        "",
        f"- **Run ID:** `{run_id}`",
        f"- **Generated:** {now}",
        f"- **Items collected:** {total}",
        f"- **Items in brief:** {in_brief}",
        f"- **Sources:** {', '.join(sorted(sources))}",
        "",
        "*AI Radar — automated intelligence pipeline.*",
    ]


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def _resolve_output_path(run_id: str, output_dir: Optional[str]) -> Path:
    base = Path(output_dir) if output_dir else Path(__file__).parent.parent / "outputs"
    base.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M")
    return base / f"brief_{timestamp}_{run_id}.md"


def _category_emoji(category: str) -> str:
    return {
        Category.AI_MODELS: "🧠",
        Category.AI_AGENTS: "🤖",
        Category.RAG_INFRA: "🏗",
        Category.VIDEO_GEN: "🎬",
        Category.IMAGE_GEN: "🖼",
        Category.OPEN_SOURCE: "🔓",
        Category.INDUSTRY_NEWS: "💼",
        Category.GEO: "🔍",
    }.get(category, "📌")
