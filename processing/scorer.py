"""
processing/scorer.py
─────────────────────
Scores each NormalizedItem across four dimensions:

  novelty_score      — Is this a new development, not just a recap?
  strategic_score    — Does this affect the competitive landscape?
  business_score     — Does this have direct business relevance?
  credibility_score  — Is the source authoritative?

Each dimension: 0–10 float.
total_score = weighted average (0–10).

Design goal: rule-based v1 that can be upgraded with an LLM
scoring pass later without changing the interface.
"""

from __future__ import annotations

import re
from storage.models import NormalizedItem, ScoredItem, Category
from utils.logger import get_logger

logger = get_logger(__name__)


# ─────────────────────────────────────────────────────────────
# Source Credibility Map
# Higher score = more authoritative signal
# ─────────────────────────────────────────────────────────────

SOURCE_CREDIBILITY: dict[str, float] = {
    "Anthropic News": 10.0,
    "OpenAI News": 10.0,
    "Meta AI Blog": 9.0,
    "Hugging Face Blog": 8.5,
    "VentureBeat AI": 8.0,
    "TechCrunch AI": 8.0,
    "The Decoder": 7.5,
    "LangChain Blog": 7.5,
    "Runway Blog": 7.5,
    "LlamaIndex Blog": 7.0,
    "Weaviate Blog": 7.0,
    "Pinecone Blog": 7.0,
    "arXiv cs.AI": 7.0,
    "arXiv cs.LG": 7.0,
    "Stability AI News": 6.5,
}
DEFAULT_CREDIBILITY = 6.0

# ─────────────────────────────────────────────────────────────
# Signal Boost Keywords (novelty / strategic importance)
# ─────────────────────────────────────────────────────────────

HIGH_NOVELTY_SIGNALS = [
    "launch", "release", "announce", "introduce", "unveil",
    "new model", "new feature", "new api", "open source",
    "research", "breakthrough", "state of the art", "sota",
    "beats", "outperforms", "surpasses",
]

HIGH_STRATEGIC_SIGNALS = [
    "gpt-4", "gpt-5", "claude", "gemini", "llama", "mistral",
    "openai", "anthropic", "google deepmind", "meta ai",
    "series a", "series b", "acquisition", "billion",
    "enterprise", "production", "api", "multimodal",
    "agent", "autonomous", "tool use",
]

HIGH_BUSINESS_SIGNALS = [
    "funding", "raises", "valuation", "revenue", "customers",
    "partnership", "enterprise", "product launch", "pricing",
    "free tier", "open source", "integration", "platform",
    "real-world", "deployment", "production-ready",
]

# Low-signal patterns that reduce score
LOW_SIGNAL_PATTERNS = [
    "tutorial", "how to", "beginner", "introduction to",
    "what is", "explained", "overview of", "getting started",
    "course", "listicle", "top 10", "best practices for",
    "roundup", "weekly digest", "summary of",
]

# Category strategic weight multipliers
CATEGORY_MULTIPLIER: dict[str, float] = {
    Category.AI_MODELS: 1.0,
    Category.AI_AGENTS: 0.95,
    Category.RAG_INFRA: 0.9,
    Category.VIDEO_GEN: 0.85,
    Category.IMAGE_GEN: 0.85,
    Category.OPEN_SOURCE: 0.9,
    Category.INDUSTRY_NEWS: 0.85,
    Category.GEO: 0.7,
    Category.UNCATEGORIZED: 0.65,
}


# ─────────────────────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────────────────────

def score_items(items: list[NormalizedItem]) -> list[ScoredItem]:
    """
    Score all items and return ScoredItem objects sorted by total_score desc.
    """
    scored = []
    for item in items:
        scored.append(_score_item(item))

    if not scored:
        logger.info("[Scorer] No items to score. Returning empty list.")
        return []

    scored.sort(key=lambda x: x.total_score, reverse=True)
    logger.info(
        f"[Scorer] Scored {len(scored)} items. "
        f"Top score: {scored[0].total_score:.1f} | "
        f"Avg: {sum(i.total_score for i in scored)/max(len(scored),1):.1f}"
    )
    return scored


def _score_item(item: NormalizedItem) -> ScoredItem:
    """Compute scores for a single item and return a ScoredItem."""
    text = f"{item.title} {item.raw_summary or ''}".lower()
    reasons = []

    # ── Novelty score ──────────────────────────────────────
    novelty = 5.0
    novelty_hits = _count_hits(text, HIGH_NOVELTY_SIGNALS)
    novelty += min(novelty_hits * 1.0, 4.0)

    low_hits = _count_hits(text, LOW_SIGNAL_PATTERNS)
    if low_hits:
        novelty -= min(low_hits * 2.0, 4.0)
        reasons.append(f"low-signal pattern detected ({low_hits}x)")

    novelty = _clamp(novelty)

    # ── Strategic score ────────────────────────────────────
    strategic = 5.0
    strat_hits = _count_hits(text, HIGH_STRATEGIC_SIGNALS)
    strategic += min(strat_hits * 1.2, 4.0)
    strategic = _clamp(strategic)

    # ── Business relevance score ───────────────────────────
    business = 5.0
    biz_hits = _count_hits(text, HIGH_BUSINESS_SIGNALS)
    business += min(biz_hits * 1.0, 4.0)

    # ArXiv papers are lower business relevance unless applied
    if "arxiv" in item.source_name.lower():
        business -= 1.5
        reasons.append("arXiv source — applied relevance reduced")

    business = _clamp(business)

    # ── Credibility score ──────────────────────────────────
    credibility = SOURCE_CREDIBILITY.get(item.source_name, DEFAULT_CREDIBILITY)

    # ── Total score with category weighting ───────────────
    raw_total = (
        novelty * 0.30
        + strategic * 0.35
        + business * 0.25
        + credibility * 0.10
    )
    multiplier = CATEGORY_MULTIPLIER.get(item.category, 0.8)
    total = _clamp(raw_total * multiplier)

    reason_str = "; ".join(reasons) if reasons else "Standard scoring"

    scored = ScoredItem(
        **item.model_dump(),
        novelty_score=round(novelty, 2),
        strategic_score=round(strategic, 2),
        business_score=round(business, 2),
        credibility_score=round(credibility, 2),
        total_score=round(total, 2),
        score_reason=reason_str,
    )

    logger.debug(
        f"[Scorer] {item.title[:60]} → "
        f"N:{novelty:.1f} S:{strategic:.1f} B:{business:.1f} "
        f"C:{credibility:.1f} → Total:{total:.1f}"
    )
    return scored


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def _count_hits(text: str, patterns: list[str]) -> int:
    """Count how many patterns appear in the text."""
    count = 0
    for p in patterns:
        if re.search(rf"\b{re.escape(p)}\b", text):
            count += 1
    return count


def _clamp(value: float, lo: float = 0.0, hi: float = 10.0) -> float:
    return max(lo, min(hi, value))
