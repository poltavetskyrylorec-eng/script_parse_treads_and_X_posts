"""Tests for Ukrainian X post filters."""

from __future__ import annotations

from datetime import datetime, timezone

from src.models import NormalizedPost
from src.settings import Settings
from src.x_post_filters import (
    filter_x_en_posts,
    filter_x_ukr_posts,
    is_original_tweet,
    is_ukrainian_tweet,
    passes_engagement_threshold,
)


def _post(**kwargs) -> NormalizedPost:
    base = {
        "id": "1",
        "platform": "twitter_x",
        "source_type": "topic",
        "source_name": "ШІ",
        "scraped_at": datetime.now(timezone.utc),
        "likes_count": 0,
        "reposts_count": 0,
        "raw_json": {},
    }
    base.update(kwargs)
    return NormalizedPost(**base)


def test_engagement_or_logic() -> None:
    assert passes_engagement_threshold(
        _post(likes_count=10, reposts_count=0),
        min_likes=10,
        min_reposts=3,
    )
    assert passes_engagement_threshold(
        _post(likes_count=2, reposts_count=3),
        min_likes=10,
        min_reposts=3,
    )
    assert not passes_engagement_threshold(
        _post(likes_count=2, reposts_count=1),
        min_likes=10,
        min_reposts=3,
    )


def test_ukrainian_by_cyrillic() -> None:
    assert is_ukrainian_tweet(_post(text="ШІ змінює маркетинг у 2026"))
    assert not is_ukrainian_tweet(_post(text="AI SEO trends only english"))


def test_exclude_reply() -> None:
    assert not is_original_tweet(_post(raw_json={"isReply": True}))


def test_filter_pipeline() -> None:
    settings = Settings(
        APIFY_TOKEN="x",
        APIFY_THREADS_PROFILES_ACTOR_ID="a",
        APIFY_THREADS_TOPICS_ACTOR_ID="b",
        CLAUDE_CODE_OAUTH_TOKEN="c",
        GOOGLE_SHEETS_SPREADSHEET_ID="s",
        GOOGLE_SERVICE_ACCOUNT_JSON_BASE64="e30=",
    )
    posts = [
        _post(text="Добрий твіт про ШІ", likes_count=15, reposts_count=0),
        _post(text="English only", likes_count=100, reposts_count=10),
        _post(
            text="Реплай",
            likes_count=50,
            reposts_count=10,
            raw_json={"isReply": True},
        ),
    ]
    out = filter_x_ukr_posts(posts, settings)
    assert len(out) == 1
    assert "ШІ" in (out[0].text or "")


def test_filter_x_en_keeps_english_high_engagement() -> None:
    settings = Settings(
        APIFY_TOKEN="x",
        APIFY_THREADS_PROFILES_ACTOR_ID="a",
        APIFY_THREADS_TOPICS_ACTOR_ID="b",
        CLAUDE_CODE_OAUTH_TOKEN="c",
        GOOGLE_SHEETS_SPREADSHEET_ID="s",
        GOOGLE_SERVICE_ACCOUNT_JSON_BASE64="e30=",
    )
    posts = [
        _post(
            text="AI SEO trends for B2B SaaS in 2026",
            likes_count=50,
            reposts_count=0,
            source_name="AI SEO",
        ),
        _post(text="low", likes_count=1, reposts_count=0),
        _post(
            text="reply",
            likes_count=100,
            raw_json={"isReply": True},
        ),
    ]
    out = filter_x_en_posts(posts, settings)
    assert len(out) == 1
    assert "AI SEO" in (out[0].text or "")
