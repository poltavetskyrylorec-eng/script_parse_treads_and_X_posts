"""Pydantic domain models for raw and normalized social posts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


Platform = Literal["threads", "twitter_x"]
SourceType = Literal["profile", "topic"]


class RawPost(BaseModel):
    """Single item from Apify dataset before normalization."""

    platform: Platform
    source_type: SourceType
    source_name: str
    topic_query: str | None = None
    item: dict[str, Any]
    scraped_at: datetime = Field(default_factory=datetime.utcnow)


class NormalizedPost(BaseModel):
    """Unified post format across platforms."""

    id: str
    platform: Platform
    source_type: SourceType
    source_name: str
    author_username: str | None = None
    author_display_name: str | None = None
    post_url: str | None = None
    text: str | None = None
    created_at: datetime | None = None
    scraped_at: datetime
    likes_count: int = 0
    replies_count: int = 0
    reposts_count: int = 0
    quotes_count: int = 0
    views_count: int = 0
    comments_count: int = 0
    hashtags: list[str] = Field(default_factory=list)
    media_urls: list[str] = Field(default_factory=list)
    topic_query: str | None = None
    language: str | None = None
    popularity_score: float = 0.0
    engagement_total: int = 0
    raw_json: dict[str, Any] = Field(default_factory=dict)


class WeeklySummary(BaseModel):
    """Claude-generated weekly trend report metadata."""

    run_at: datetime
    period_start: datetime
    period_end: datetime
    total_posts: int
    summary_text: str
    summary_sections: list[str] = Field(default_factory=list)
    topics_analysis: str = ""
    profiles_analysis: str = ""
    claude_model: str
    success: bool = True
    error_message: str | None = None
