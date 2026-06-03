"""Tests for popularity scoring."""

from __future__ import annotations

from datetime import datetime, timezone

from src.models import NormalizedPost
from src.scoring import apply_scores, compute_popularity_score, sort_by_popularity


def _post(**kwargs: int) -> NormalizedPost:
    base = dict(
        id="1",
        platform="threads",
        source_type="profile",
        source_name="@x",
        scraped_at=datetime.now(timezone.utc),
    )
    return NormalizedPost(**base, **{  # type: ignore[arg-type]
        "likes_count": kwargs.get("likes", 0),
        "replies_count": kwargs.get("replies", 0),
        "comments_count": kwargs.get("comments", 0),
        "reposts_count": kwargs.get("reposts", 0),
        "quotes_count": kwargs.get("quotes", 0),
        "views_count": kwargs.get("views", 0),
    })


def test_popularity_score_formula() -> None:
    post = _post(likes=10, replies=2, comments=1, reposts=3, quotes=1, views=1000)
    score = compute_popularity_score(post)
    expected = 10 * 1 + 2 * 3 + 1 * 3 + 3 * 5 + 1 * 4 + 1000 * 0.01
    assert score == expected


def test_none_metrics_treated_as_zero() -> None:
    post = NormalizedPost(
        id="x",
        platform="threads",
        source_type="topic",
        source_name="q",
        scraped_at=datetime.now(timezone.utc),
    )
    assert compute_popularity_score(post) == 0.0


def test_apply_scores_and_sort() -> None:
    low = _post(likes=1)
    high = _post(likes=100, reposts=10)
    scored = apply_scores([low, high])
    sorted_posts = sort_by_popularity(scored)
    assert sorted_posts[0].likes_count == 100
    assert sorted_posts[0].popularity_score > sorted_posts[1].popularity_score
    assert sorted_posts[0].engagement_total >= 100
