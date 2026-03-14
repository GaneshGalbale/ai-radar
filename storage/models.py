"""
storage/models.py
─────────────────
Pydantic schemas shared across the entire AI Radar pipeline.
Every module works with these models — normalizer produces them,
scorer annotates them, summarizer enriches them.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field
import hashlib


# ─────────────────────────────────────────────────────────────
# Enums
# ─────────────────────────────────────────────────────────────

class SourceType(str, Enum):
    RSS = "rss"
    WEBPAGE = "webpage"


class Category(str, Enum):
    AI_MODELS = "AI Models / LLMs"
    IMAGE_GEN = "Image Generation"
    VIDEO_GEN = "Video Generation"
    AI_AGENTS = "AI Agents / Chatbots"
    RAG_INFRA = "RAG / Infrastructure"
    OPEN_SOURCE = "Open Source AI"
    INDUSTRY_NEWS = "AI Industry News"
    GEO = "GEO"
    UNCATEGORIZED = "Uncategorized"


# ─────────────────────────────────────────────────────────────
# Source Config Model
# ─────────────────────────────────────────────────────────────

class SourceConfig(BaseModel):
    source_name: str
    source_type: SourceType
    url: str
    default_category: str
    enabled: bool = True
    extraction_hint: Optional[str] = None


# ─────────────────────────────────────────────────────────────
# Core Normalized Article Model
# ─────────────────────────────────────────────────────────────

class NormalizedItem(BaseModel):
    source_name: str
    source_type: SourceType
    source_url: str
    article_url: str
    title: str
    published_at: Optional[str] = None     # ISO 8601 string
    raw_summary: Optional[str] = None
    raw_content: Optional[str] = None
    category: str = Category.UNCATEGORIZED
    tags: list[str] = Field(default_factory=list)
    fetched_at: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat()
    )
    hash_id: str = ""

    def model_post_init(self, __context) -> None:
        if not self.hash_id:
            raw = f"{self.title}|{self.article_url}"
            self.hash_id = hashlib.sha256(raw.encode()).hexdigest()[:16]


# ─────────────────────────────────────────────────────────────
# Scored Item — extends NormalizedItem with scoring metadata
# ─────────────────────────────────────────────────────────────

class ScoredItem(NormalizedItem):
    novelty_score: float = 0.0
    strategic_score: float = 0.0
    business_score: float = 0.0
    credibility_score: float = 0.0
    total_score: float = 0.0          # 0–10 scale
    score_reason: Optional[str] = None


# ─────────────────────────────────────────────────────────────
# Summarized Item — extends ScoredItem with LLM output
# ─────────────────────────────────────────────────────────────

class SummarizedItem(ScoredItem):
    brief_title: Optional[str] = None
    what_happened: Optional[str] = None
    why_it_matters: Optional[str] = None
    takeaway: Optional[str] = None
    summarized: bool = False


# ─────────────────────────────────────────────────────────────
# Trend Analysis Output
# ─────────────────────────────────────────────────────────────

class TrendAnalysis(BaseModel):
    trend_bullets: list[str] = Field(default_factory=list)
    overall_insight: str = ""
    generated_at: str = Field(
        default_factory=lambda: datetime.utcnow().isoformat()
    )


# ─────────────────────────────────────────────────────────────
# Run Metadata — tracks each pipeline execution
# ─────────────────────────────────────────────────────────────

class PipelineRun(BaseModel):
    run_id: str
    started_at: str
    completed_at: Optional[str] = None
    mode: str = "brief"
    days_lookback: int = 4
    total_fetched: int = 0
    total_after_dedup: int = 0
    total_scored: int = 0
    total_in_brief: int = 0
    sources_ok: list[str] = Field(default_factory=list)
    sources_failed: list[str] = Field(default_factory=list)
    output_path: Optional[str] = None


# ─────────────────────────────────────────────────────────────
# Source Health Log
# ─────────────────────────────────────────────────────────────

class SourceLog(BaseModel):
    run_id: str
    source_name: str
    source_type: SourceType
    success: bool
    items_fetched: int = 0
    error_message: Optional[str] = None
    duration_seconds: float = 0.0
