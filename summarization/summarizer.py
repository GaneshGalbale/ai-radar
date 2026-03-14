"""
summarization/summarizer.py
────────────────────────────
Generates ready summaries for top-scored items.

Design:
  - Batches 5 items per LLM call to minimize API cost
  - Structured JSON output parsed into SummarizedItem fields
  - Supports Anthropic Claude (default) or any OpenAI-compatible API
  - Fails gracefully — items without summaries still pass through

Prompt philosophy:
  - Sharp analyst voice, not a news bot
  - Every item must answer "why should the reader care?"
  - No hype, no vague phrases
  - Output must be slide-ready
"""

from __future__ import annotations

import json
import os
import time
from typing import Optional

from storage.models import ScoredItem, SummarizedItem
from utils.logger import get_logger

logger = get_logger(__name__)

BATCH_SIZE = 5
API_RETRY_DELAY = 3.0

# ─────────────────────────────────────────────────────────────
# Summarization Prompt
# ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are a senior AI industry analyst preparing a concise weekly brief for technology professionals.

Your job is to transform raw AI news items into sharp, relevant summaries.

Rules you must follow:
- Write in clear, direct English. No jargon unless absolutely necessary.
- Never use hype phrases like "game-changing", "revolutionary", "landmark", "groundbreaking".
- Never write passive summaries like "Company X announced Y." Add interpretation.
- Every item must answer the implicit question: "Why should the reader care?"
- Founder Takeaway must be actionable or strategic — not just a restatement of what happened.
- Keep each field concise. What Happened: 1-2 sentences. Why It Matters: 1-2 sentences. Takeaway: 1 sentence.
- If an item is not genuinely relevant to someone building an AI product, set skip: true.

Output format: Return ONLY a valid JSON array. No preamble, no markdown, no explanation.
Each element must have these exact keys:
  index, brief_title, what_happened, why_it_matters, takeaway, skip

The "index" field must match the input index number exactly."""

USER_PROMPT_TEMPLATE = """Summarize the following {n} AI news items for a brief.

Items:
{items_block}

Return a JSON array with one object per item, using the exact keys:
index, brief_title, what_happened, why_it_matters, takeaway, skip

Remember: skip=true if the item is not genuinely relevant to AI professionals."""


# ─────────────────────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────────────────────

def summarize_items(
    items: list[ScoredItem],
    top_n: int = 15,
) -> list[SummarizedItem]:
    """
    Summarize the top_n scored items.
    Items below the cutoff are converted to SummarizedItem without summaries.
    """
    top_items = items[:top_n]
    rest = items[top_n:]

    logger.info(f"[Summarizer] Summarizing top {len(top_items)} items in batches of {BATCH_SIZE}")

    summarized: list[SummarizedItem] = []

    # Process top items in batches
    for i in range(0, len(top_items), BATCH_SIZE):
        batch = top_items[i:i + BATCH_SIZE]
        results = _summarize_batch(batch, batch_offset=i)
        summarized.extend(results)
        if i + BATCH_SIZE < len(top_items):
            time.sleep(API_RETRY_DELAY)

    # Pass through remaining items unsummarized
    for item in rest:
        summarized.append(SummarizedItem(**item.model_dump()))

    logger.info(
        f"[Summarizer] Done. "
        f"{sum(1 for i in summarized if i.summarized)} summarized, "
        f"{sum(1 for i in summarized if not i.summarized)} passed through."
    )
    return summarized


# ─────────────────────────────────────────────────────────────
# Batch Summarization
# ─────────────────────────────────────────────────────────────

def _summarize_batch(
    batch: list[ScoredItem],
    batch_offset: int = 0,
) -> list[SummarizedItem]:
    """
    Call the LLM to summarize a batch of items.
    Returns SummarizedItem for each, with fallback if LLM fails.
    """
    items_block = _format_items_block(batch, batch_offset)
    prompt = USER_PROMPT_TEMPLATE.format(n=len(batch), items_block=items_block)

    try:
        raw_response = _call_llm(prompt)
        parsed = _parse_response(raw_response, batch, batch_offset)
        return parsed

    except Exception as e:
        logger.error(f"[Summarizer] Batch failed: {e}. Falling back to no-summary items.")
        return [SummarizedItem(**item.model_dump()) for item in batch]


def _format_items_block(items: list[ScoredItem], offset: int) -> str:
    """Format items as a numbered block for the prompt."""
    lines = []
    for i, item in enumerate(items):
        idx = offset + i
        text = item.raw_summary or item.raw_content or "(no summary available)"
        lines.append(
            f"[{idx}] SOURCE: {item.source_name} | CATEGORY: {item.category}\n"
            f"    TITLE: {item.title}\n"
            f"    CONTENT: {text[:400]}\n"
        )
    return "\n".join(lines)


def _parse_response(
    raw: str,
    batch: list[ScoredItem],
    offset: int,
) -> list[SummarizedItem]:
    """Parse LLM JSON response into SummarizedItem objects."""
    # Strip potential markdown fences
    clean = raw.strip()
    if clean.startswith("```"):
        clean = clean.split("```")[1]
        if clean.startswith("json"):
            clean = clean[4:]
    clean = clean.strip()

    parsed_list = json.loads(clean)
    result_map: dict[int, dict] = {int(r["index"]): r for r in parsed_list}

    summarized = []
    for i, item in enumerate(batch):
        idx = offset + i
        data = result_map.get(idx)

        if not data or data.get("skip"):
            logger.debug(f"[Summarizer] Skipped or missing: {item.title[:60]}")
            summarized.append(SummarizedItem(**item.model_dump()))
            continue

        summarized.append(SummarizedItem(
            **item.model_dump(),
            brief_title=data.get("brief_title", item.title),
            what_happened=data.get("what_happened"),
            why_it_matters=data.get("why_it_matters"),
            takeaway=data.get("takeaway"),
            summarized=True,
        ))

    return summarized


# ─────────────────────────────────────────────────────────────
# LLM API Call
# ─────────────────────────────────────────────────────────────

def _call_llm(prompt: str) -> str:
    """
    Call the configured LLM. Defaults to Anthropic Claude.
    Set LLM_PROVIDER=openai or LLM_PROVIDER=mistral to use others.
    """
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()

    if provider == "anthropic":
        return _call_anthropic(prompt)
    elif provider == "openai":
        return _call_openai(prompt)
    elif provider == "mistral":
        return _call_mistral(prompt)
    else:
        raise ValueError(f"Unknown LLM_PROVIDER: {provider}. Use 'anthropic', 'openai', or 'mistral'.")


def _call_anthropic(prompt: str) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    response = client.messages.create(
        model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


def _call_openai(prompt: str) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        temperature=0.3,
        max_tokens=2048,
    )
    return response.choices[0].message.content


def _call_mistral(prompt: str) -> str:
    from mistralai import Mistral
    from mistralai.models import SDKError
    client = Mistral(api_key=os.environ["MISTRAL_API_KEY"])
    
    max_retries = 3
    base_delay = 2.0
    
    for attempt in range(max_retries):
        try:
            response = client.chat.complete(
                model=os.getenv("MISTRAL_MODEL", "mistral-large-latest"),
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=2048,
            )
            return response.choices[0].message.content
        except Exception as e:
            # Handle rate limits (429) and bad gateways (502)
            is_retryable = "429" in str(e) or "502" in str(e) or "rate_limited" in str(e).lower()
            
            if is_retryable and attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)
                logger.warning(f"[Summarizer] Mistral API error: {e}. Retrying in {delay}s... (Attempt {attempt + 1}/{max_retries})")
                time.sleep(delay)
                continue
            raise e
