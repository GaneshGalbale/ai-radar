"""
reporting/slide_formatter.py
─────────────────────────────
Converts summarized items into slide-ready markdown.

Each "slide" has:
  - Headline (bold, short)
  - What Happened (1–2 sentences)
  - Why It Matters (1–2 sentences)
  - Founder Takeaway (1 crisp action/observation)

Output is a single markdown file formatted as slide blocks.
Easy to paste into Notion, Slides, or any deck tool.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from storage.models import SummarizedItem
from utils.logger import get_logger

logger = get_logger(__name__)


def generate_slide_deck(
    items: list[SummarizedItem],
    run_id: str,
    output_dir: Optional[str] = None,
) -> str:
    """Generate a slide-formatted markdown file. Returns file path."""
    output_path = _resolve_output_path(run_id, output_dir)
    summarized = [i for i in items if i.summarized]

    lines = _build_slide_deck(summarized)
    content = "\n".join(lines)
    output_path.write_text(content, encoding="utf-8")
    logger.info(f"[Slides] Slide deck saved → {output_path}")
    return str(output_path)


def _build_slide_deck(items: list[SummarizedItem]) -> list[str]:
    now = datetime.now(timezone.utc).strftime("%B %d, %Y")
    lines = [
        f"# AI Radar — Slide Brief",
        f"*{now} · {len(items)} slides*",
        "",
        "---",
        "",
    ]

    for i, item in enumerate(items, 1):
        title = item.brief_title or item.title
        lines += [
            f"## Slide {i}: {title}",
            "",
            f"**Category:** {item.category}  ",
            f"**Source:** {item.source_name}",
            "",
            f"**What Happened**  ",
            f"{item.what_happened or '_Not available._'}",
            "",
            f"**Why It Matters**  ",
            f"{item.why_it_matters or '_Not available._'}",
            "",
            f"**Founder Takeaway**  ",
            f"{item.founder_takeaway or '_Not available._'}",
            "",
            f"[Read more →]({item.article_url})",
            "",
            "---",
            "",
        ]

    return lines


def _resolve_output_path(run_id: str, output_dir: Optional[str]) -> Path:
    base = Path(output_dir) if output_dir else Path(__file__).parent.parent / "outputs"
    base.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M")
    return base / f"slide_deck_{timestamp}_{run_id}.md"
