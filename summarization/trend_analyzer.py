"""
summarization/trend_analyzer.py
────────────────────────────────
Synthesizes macro-level trends across all top items in a run.

Input:  titles + categories of the top summarized items
Output: TrendAnalysis with 2–5 opinionated trend bullets + 1 overall insight

Design:
  - Prompt receives only titles + categories (not full summaries)
    to stay grounded and avoid hallucinated patterns
  - Output must be opinionated — claims, not observations
  - Structured JSON output for clean integration into the brief
"""

from __future__ import annotations

import json
import os
from storage.models import SummarizedItem, TrendAnalysis
from utils.logger import get_logger

logger = get_logger(__name__)

# ─────────────────────────────────────────────────────────────
# Trend Synthesis Prompt
# ─────────────────────────────────────────────────────────────

TREND_SYSTEM_PROMPT = """You are a strategic AI analyst writing for a professional audience.

Your task: identify genuine macro-level patterns across a batch of AI news items.

Rules:
- Write opinionated CLAIMS, not neutral observations.
  Good: "The competitive moat is shifting from raw model quality to workflow integration."
  Bad: "Models are improving across the board."
- Each trend bullet must be a full sentence that a reader could agree or disagree with.
- The overall_insight must be one sharp sentence that captures the single most important signal this week.
- Do not repeat information across bullets.
- Focus on what this means for professionals building AI products — not just what happened.
- If there are fewer than 3 distinct trends, that's fine. Don't invent trends.

Output: Return ONLY valid JSON with this exact structure:
{
  "trend_bullets": ["...", "...", "..."],
  "overall_insight": "..."
}"""

TREND_USER_TEMPLATE = """Here are {n} AI news items from the past {days} days.
Analyze them and identify 2–5 macro-level trends relevant to AI professionals.

Items (title | category):
{items_block}

Return JSON with keys: trend_bullets (list), overall_insight (string)."""


# ─────────────────────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────────────────────

def analyze_trends(
    items: list[SummarizedItem],
    days: int = 4,
    top_n: int = 20,
) -> TrendAnalysis:
    """
    Generate trend analysis from the top summarized items.

    Uses only titles + categories to keep the LLM grounded.
    """
    top_items = [i for i in items if i.summarized][:top_n]

    if not top_items:
        logger.warning("[Trends] No summarized items available for trend analysis.")
        return TrendAnalysis(
            trend_bullets=["Insufficient data for trend analysis this period."],
            overall_insight="Not enough items were collected to identify clear trends.",
        )

    items_block = "\n".join(
        f"- {item.brief_title or item.title} | {item.category}"
        for item in top_items
    )

    prompt = TREND_USER_TEMPLATE.format(
        n=len(top_items),
        days=days,
        items_block=items_block,
    )

    logger.info(f"[Trends] Analyzing trends across {len(top_items)} items...")

    try:
        raw = _call_llm(prompt)
        return _parse_trend_response(raw)
    except Exception as e:
        logger.error(f"[Trends] Trend analysis failed: {e}")
        return TrendAnalysis(
            trend_bullets=["Trend analysis could not be completed this run."],
            overall_insight="Manual review of top items recommended.",
        )


# ─────────────────────────────────────────────────────────────
# Response Parsing
# ─────────────────────────────────────────────────────────────

def _parse_trend_response(raw: str) -> TrendAnalysis:
    """Parse LLM JSON into a TrendAnalysis object."""
    clean = raw.strip()
    if clean.startswith("```"):
        parts = clean.split("```")
        clean = parts[1] if len(parts) > 1 else clean
        if clean.startswith("json"):
            clean = clean[4:]
    clean = clean.strip()

    data = json.loads(clean)

    bullets = data.get("trend_bullets", [])
    insight = data.get("overall_insight", "")

    if not isinstance(bullets, list):
        bullets = [str(bullets)]

    return TrendAnalysis(
        trend_bullets=bullets[:5],
        overall_insight=insight,
    )


# ─────────────────────────────────────────────────────────────
# LLM Call
# ─────────────────────────────────────────────────────────────

def _call_llm(prompt: str) -> str:
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()

    if provider == "anthropic":
        import anthropic
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        response = client.messages.create(
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
            max_tokens=1024,
            system=TREND_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text

    elif provider == "openai":
        from openai import OpenAI
        client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": TREND_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
            max_tokens=1024,
        )
        return response.choices[0].message.content

    elif provider == "mistral":
        from mistralai import Mistral
        client = Mistral(api_key=os.environ["MISTRAL_API_KEY"])
        response = client.chat.complete(
            model=os.getenv("MISTRAL_MODEL", "mistral-large-latest"),
            messages=[
                {"role": "system", "content": TREND_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
            max_tokens=1024,
        )
        return response.choices[0].message.content

    raise ValueError(f"Unknown LLM_PROVIDER: {provider}")
