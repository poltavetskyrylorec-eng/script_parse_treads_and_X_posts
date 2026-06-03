"""Tests for deduplication logic."""

from __future__ import annotations

from datetime import datetime, timezone

from src.deduplicator import deduplicate_posts
from src.models import NormalizedPost


def _post(
    post_id: str = "1",
    url: str | None = "https://example.com/1",
    text: str = "Same text",
    author: str = "user1",
) -> NormalizedPost:
    return NormalizedPost(
        id=post_id,
        platform="threads",
        source_type="profile",
        source_name="@user1",
        author_username=author,
        post_url=url,
        text=text,
        scraped_at=datetime.now(timezone.utc),
    )


def test_deduplicate_by_url() -> None:
    posts = [
        _post(post_id="a", url="https://example.com/dup"),
        _post(post_id="b", url="https://example.com/dup"),
    ]
    result = deduplicate_posts(posts)
    assert len(result) == 1


def test_deduplicate_by_content_hash_when_no_url() -> None:
    posts = [
        _post(post_id="a", url=None, text="Identical content here"),
        _post(post_id="b", url=None, text="Identical content here"),
    ]
    result = deduplicate_posts(posts)
    assert len(result) == 1


def test_deduplicate_keeps_distinct_posts() -> None:
    posts = [
        _post(post_id="a", url="https://example.com/1", text="one"),
        _post(post_id="b", url="https://example.com/2", text="two"),
    ]
    result = deduplicate_posts(posts)
    assert len(result) == 2
