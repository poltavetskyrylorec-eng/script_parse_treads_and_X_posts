"""Popularity scoring for normalized posts."""

from __future__ import annotations

from src.models import NormalizedPost

LIKES_WEIGHT = 1.0
REPLIES_WEIGHT = 3.0
COMMENTS_WEIGHT = 3.0
REPOSTS_WEIGHT = 5.0
QUOTES_WEIGHT = 4.0
VIEWS_WEIGHT = 0.01


def _safe(value: int | None) -> int:
    return value if value is not None else 0


def compute_engagement_total(post: NormalizedPost) -> int:
    """Sum of primary engagement metrics (excluding views)."""
    return (
        _safe(post.likes_count)
        + _safe(post.replies_count)
        + _safe(post.comments_count)
        + _safe(post.reposts_count)
        + _safe(post.quotes_count)
    )


def compute_popularity_score(post: NormalizedPost) -> float:
    """
    Weighted popularity score.

    popularity_score =
        likes * 1 + replies * 3 + comments * 3
        + reposts * 5 + quotes * 4 + views * 0.01
    """
    return (
        _safe(post.likes_count) * LIKES_WEIGHT
        + _safe(post.replies_count) * REPLIES_WEIGHT
        + _safe(post.comments_count) * COMMENTS_WEIGHT
        + _safe(post.reposts_count) * REPOSTS_WEIGHT
        + _safe(post.quotes_count) * QUOTES_WEIGHT
        + _safe(post.views_count) * VIEWS_WEIGHT
    )


def apply_scores(posts: list[NormalizedPost]) -> list[NormalizedPost]:
    """Attach engagement_total and popularity_score to each post."""
    scored: list[NormalizedPost] = []
    for post in posts:
        engagement = compute_engagement_total(post)
        score = compute_popularity_score(post)
        scored.append(
            post.model_copy(
                update={
                    "engagement_total": engagement,
                    "popularity_score": score,
                },
            ),
        )
    return scored


def sort_by_popularity(posts: list[NormalizedPost]) -> list[NormalizedPost]:
    """Sort descending by popularity_score."""
    return sorted(posts, key=lambda p: p.popularity_score, reverse=True)
