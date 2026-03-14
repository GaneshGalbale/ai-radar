"""
processing/categorizer.py
──────────────────────────
Assigns a primary category to each NormalizedItem.

Priority order:
  1. Source-level default_category (set during normalization)
  2. Keyword override (title + summary scan)
  3. Falls back to default if no keyword match

Also assigns `tags` — multiple signals an item can carry
without forcing a single category bucket.

Designed for easy extension: add an LLM categorization
pass as a final override stage when needed.
"""

from __future__ import annotations

import re
from storage.models import NormalizedItem, Category
from utils.logger import get_logger

logger = get_logger(__name__)


# ─────────────────────────────────────────────────────────────
# Keyword Rules
# Each rule: (pattern_list, category_string, tag_list)
# Patterns are matched case-insensitively against title + summary
# ─────────────────────────────────────────────────────────────

KEYWORD_RULES: list[tuple[list[str], str, list[str]]] = [
    (
        ["claude", "gpt-", "gpt4", "gpt-4", "gemini", "mistral", "llama",
         "falcon", "phi-", "qwen", "deepseek", "groq", "cohere",
         "language model", "foundation model", "llm", "reasoning model",
         "multimodal model", "o1", "o3", "sonnet", "opus", "haiku"],
        Category.AI_MODELS,
        ["llm", "foundation-model"],
    ),
    (
        ["stable diffusion", "midjourney", "dall-e", "dalle",
         "text-to-image", "image generation", "diffusion model",
         "imagen", "firefly", "flux", "leonardo", "image synthesis",
         "generative image", "aesthetic", "design ai"],
        Category.IMAGE_GEN,
        ["image-gen", "diffusion"],
    ),
    (
        ["sora", "runway", "pika", "kling", "veo", "lumiere",
         "text-to-video", "video generation", "video model",
         "cinematic ai", "video synthesis", "ai video",
         "video editing", "animated", "gen-2", "gen-3"],
        Category.VIDEO_GEN,
        ["video-gen"],
    ),
    (
        ["agent", "agentic", "autonomous", "workflow", "tool use",
         "tool calling", "multi-agent", "crewai", "autogen", "langgraph",
         "chatbot", "assistant", "copilot", "function calling",
         "task automation", "orchestration", "computer use"],
        Category.AI_AGENTS,
        ["agents", "automation"],
    ),
    (
        ["retrieval", "rag", "vector database", "vector db", "embedding",
         "hybrid search", "pinecone", "weaviate", "chroma", "qdrant",
         "milvus", "faiss", "rerank", "semantic search", "knowledge graph",
         "llamaindex", "llama index", "haystack", "inference", "mlops",
         "model serving", "vllm", "triton", "quantization", "fine-tuning",
         "finetuning", "lora", "qlora", "infrastructure"],
        Category.RAG_INFRA,
        ["rag", "infrastructure", "vector-db"],
    ),
    (
        ["open source", "open-source", "github", "apache license",
         "mit license", "weights released", "community release",
         "open weights", "hugging face", "huggingface",
         "model card", "model hub", "open model"],
        Category.OPEN_SOURCE,
        ["open-source"],
    ),
    (
        ["funding", "series a", "series b", "series c", "valuation",
         "acquisition", "merger", "ipo", "product launch", "product release",
         "market", "revenue", "partnership", "enterprise", "api launch",
         "platform launch", "startup", "investment", "raises"],
        Category.INDUSTRY_NEWS,
        ["business", "funding"],
    ),
    (
        ["search visibility", "ai search", "ranking in llm",
         "generative engine", "geo", "llm ranking", "citation in ai",
         "appear in chatgpt", "appear in gemini"],
        Category.GEO,
        ["geo", "search"],
    ),
]


# ─────────────────────────────────────────────────────────────
# Main Entry Point
# ─────────────────────────────────────────────────────────────

def categorize_items(items: list[NormalizedItem]) -> list[NormalizedItem]:
    """Assign category and tags to each item. Mutates items in place."""
    for item in items:
        category, tags = _classify(item)
        item.category = category
        item.tags = list(set(item.tags + tags))

    return items


def _classify(item: NormalizedItem) -> tuple[str, list[str]]:
    """
    Return (category, tags) for an item.
    Keyword rules override the source default category.
    """
    text = _get_text(item)
    matched_tags: list[str] = []

    for patterns, category, tags in KEYWORD_RULES:
        if _matches_any(text, patterns):
            matched_tags.extend(tags)
            # First keyword match wins as primary category
            # But keep scanning to collect all matching tags
            if matched_tags and category not in (Category.GEO,):
                # Return on first strong category match
                # Collect remaining tags passively
                return category, _collect_all_tags(text)

    # No keyword override — use source default
    return item.category, _collect_all_tags(text)


def _collect_all_tags(text: str) -> list[str]:
    """Collect all matching tags from all rules for a piece of text."""
    tags: list[str] = []
    for patterns, _, rule_tags in KEYWORD_RULES:
        if _matches_any(text, patterns):
            tags.extend(rule_tags)
    return list(set(tags))


def _get_text(item: NormalizedItem) -> str:
    """Combine title + summary for matching."""
    parts = [item.title or "", item.raw_summary or ""]
    return " ".join(parts).lower()


def _matches_any(text: str, patterns: list[str]) -> bool:
    """Return True if any pattern is found in the text (word-boundary aware)."""
    for pattern in patterns:
        # Use word boundary for short tokens to avoid false matches
        escaped = re.escape(pattern.lower())
        if re.search(rf"\b{escaped}\b", text):
            return True
    return False
