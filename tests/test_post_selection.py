"""Tests for Claude input post selection."""

from __future__ import annotations

from datetime import datetime, timezone

from src.models import NormalizedPost
from src.post_selection import (
    collect_selected_posts_for_sheet,
    enrich_posts_reloaded_from_sheet,
    normalize_topic_query_key,
    select_profile_posts_for_analysis,
    split_posts_for_analysis,
    top_posts_per_profile,
    top_posts_per_topic,
)


def _post(
    post_id: str,
    source_type: str,
    topic_query: str | None = None,
    score: float = 0.0,
) -> NormalizedPost:
    return NormalizedPost(
        id=post_id,
        platform="threads",
        source_type=source_type,  # type: ignore[arg-type]
        source_name=topic_query or "@user",
        topic_query=topic_query,
        scraped_at=datetime.now(timezone.utc),
        popularity_score=score,
    )


def test_top_posts_per_topic_maps_apify_suffix_key() -> None:
    query = "GEO SEO AI search 2026"
    posts = [
        _post("a", "topic", "GEO SEO AI search 2026 -filter:replies", score=50),
        _post("b", "topic", query, score=10),
    ]
    result = top_posts_per_topic(posts, per_topic=10, configured_queries=[query])
    assert len(result[query]) == 2


def test_top_posts_per_topic_limits_to_n() -> None:
    query = '"ШІ" OR "штучний інтелект"'
    posts = [
        _post("a", "topic", query, score=10),
        _post("b", "topic", query, score=100),
        _post("c", "topic", query, score=50),
    ]
    result = top_posts_per_topic(posts, per_topic=2, configured_queries=[query])
    assert len(result[query]) == 2
    assert result[query][0].id == "b"
    assert result[query][1].id == "c"


def test_top_posts_per_topic_all_configured_queries_present() -> None:
    q1 = "query one"
    q2 = "query two"
    posts = [_post("x", "topic", q1, score=5)]
    result = top_posts_per_topic(posts, per_topic=10, configured_queries=[q1, q2])
    assert q1 in result
    assert q2 in result
    assert len(result[q2]) == 0


def test_split_and_profile_cap() -> None:
    posts = [
        _post("p1", "profile", score=1),
        _post("p2", "profile", score=99),
        _post("t1", "topic", "q", score=50),
    ]
    profiles, topics = split_posts_for_analysis(posts)
    assert len(profiles) == 2
    assert len(topics) == 1
    capped = select_profile_posts_for_analysis(profiles, max_posts=1)
    assert len(capped) == 1
    assert capped[0].id == "p2"


def test_enrich_x_reload_all_topics() -> None:
    post = NormalizedPost(
        id="x1",
        platform="twitter_x",
        source_type="topic",
        source_name="sheet_reload",
        post_url="https://x.com/user/status/1",
        topic_query=None,
        scraped_at=datetime.now(timezone.utc),
    )
    enriched = enrich_posts_reloaded_from_sheet(
        [post],
        platform="twitter_x",
        topic_queries_key="twitter_x_ukr",
    )
    assert enriched[0].source_type == "topic"
    assert enriched[0].platform == "twitter_x"


def test_top_posts_per_profile_limits_each_account() -> None:
    posts = [
        _post("a1", "profile", score=1),
        _post("a2", "profile", score=99),
        _post("b1", "profile", score=50),
    ]
    for p in posts:
        object.__setattr__(p, "post_url", None)  # type: ignore[misc]
    posts[0] = posts[0].model_copy(
        update={
            "post_url": "https://www.threads.com/@gregisenberg/post/1",
            "author_username": "gregisenberg",
        },
    )
    posts[1] = posts[1].model_copy(
        update={
            "post_url": "https://www.threads.com/@gregisenberg/post/2",
            "author_username": "gregisenberg",
        },
    )
    posts[2] = posts[2].model_copy(
        update={
            "post_url": "https://www.threads.com/@sahilbloom/post/1",
            "author_username": "sahilbloom",
        },
    )
    # Monkeypatch config via only matching tracked users in buckets
    from unittest.mock import patch

    with patch(
        "src.post_selection.load_sources_config",
        return_value={
            "threads_profiles_en": [
                "https://www.threads.com/@gregisenberg",
                "https://www.threads.com/@sahilbloom",
            ],
        },
    ):
        result = top_posts_per_profile(
            posts,
            per_profile=1,
            profiles_key="threads_profiles_en",
        )
    assert len(result) == 2
    assert result[0].id == "a2"
    assert result[1].id == "b1"


def test_collect_selected_posts_dedup() -> None:
    q = "query"
    topics = {q: [_post("t1", "topic", q), _post("dup", "topic", q)]}
    profiles = [_post("dup", "profile"), _post("p2", "profile")]
    merged = collect_selected_posts_for_sheet(topics, profiles)
    ids = [p.id for p in merged]
    assert ids.count("dup") == 1
    assert len(merged) == 3
