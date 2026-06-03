"""Tests for post normalization and date filtering."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from src.models import RawPost
from src.normalizer import filter_by_period, normalize_raw_posts, normalize_single
from src.utils import previous_calendar_week_bounds


def _raw(item: dict, platform: str = "threads") -> RawPost:
    return RawPost(
        platform=platform,  # type: ignore[arg-type]
        source_type="profile",
        source_name="@test",
        item=item,
        scraped_at=datetime.now(timezone.utc),
    )


def test_normalize_extracts_text_from_caption() -> None:
    post = normalize_single(_raw({"caption": "Hello Threads", "id": "1"}))
    assert post.text == "Hello Threads"
    assert post.id == "1"


def test_normalize_extracts_url_and_likes_variants() -> None:
    post = normalize_single(
        _raw(
            {
                "postUrl": "https://www.threads.com/post/abc",
                "likeCount": 42,
                "repliesCount": 3,
            },
        ),
    )
    assert post.post_url == "https://www.threads.com/post/abc"
    assert post.likes_count == 42
    assert post.replies_count == 3


def test_normalize_twitter_style_fields() -> None:
    post = normalize_single(
        _raw(
            {
                "body": "Tweet text",
                "link": "https://x.com/user/status/1",
                "favorite_count": 10,
                "retweet_count": 2,
            },
            platform="twitter_x",
        ),
    )
    assert post.text == "Tweet text"
    assert post.post_url == "https://x.com/user/status/1"
    assert post.likes_count == 10
    assert post.reposts_count == 2


def test_filter_by_period_keeps_previous_week_only() -> None:
    ref = datetime(2025, 6, 9, 6, 0, tzinfo=ZoneInfo("Europe/Kyiv"))
    period_start, period_end = previous_calendar_week_bounds(ref, "Europe/Kyiv")

    in_week = normalize_single(
        _raw(
            {
                "id": "in",
                "text": "ok",
                "createdAt": datetime(
                    2025, 6, 5, 12, 0, tzinfo=ZoneInfo("Europe/Kyiv"),
                ).isoformat(),
            },
        ),
    )
    too_old = normalize_single(
        _raw(
            {
                "id": "old",
                "text": "nope",
                "createdAt": datetime(
                    2025, 5, 20, 12, 0, tzinfo=ZoneInfo("Europe/Kyiv"),
                ).isoformat(),
            },
        ),
    )
    filtered = filter_by_period([in_week, too_old], period_start, period_end)
    ids = {p.id for p in filtered}
    assert "in" in ids
    assert "old" not in ids


def test_normalize_raw_posts_filters_outside_previous_week() -> None:
    ref = datetime(2025, 6, 9, 6, 0, tzinfo=ZoneInfo("Europe/Kyiv"))
    period_start, period_end = previous_calendar_week_bounds(ref, "Europe/Kyiv")

    raw_in = _raw(
        {
            "id": "1",
            "createdAt": datetime(
                2025, 6, 4, 10, 0, tzinfo=ZoneInfo("Europe/Kyiv"),
            ).isoformat(),
        },
    )
    raw_out = _raw(
        {
            "id": "2",
            "createdAt": datetime(
                2025, 6, 1, 10, 0, tzinfo=ZoneInfo("Europe/Kyiv"),
            ).isoformat(),
        },
    )
    result = normalize_raw_posts([raw_in, raw_out], period_start, period_end)
    assert len(result) == 1
    assert result[0].id == "1"
