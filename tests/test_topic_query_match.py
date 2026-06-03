"""Tests for search query key normalization."""

from __future__ import annotations

from src.post_selection import normalize_topic_query_key


def test_normalize_strips_filter_replies_suffix() -> None:
    queries = ["GEO SEO AI search 2026", "B2B marketing AI"]
    key = normalize_topic_query_key(
        "GEO SEO AI search 2026 -filter:replies",
        queries,
    )
    assert key == "GEO SEO AI search 2026"


def test_normalize_exact_and_fuzzy() -> None:
    queries = ["SaaS growth founder", "B2B marketing AI"]
    assert normalize_topic_query_key("SaaS growth founder", queries) == "SaaS growth founder"
    assert (
        normalize_topic_query_key("something SaaS growth founder extra", queries)
        == "SaaS growth founder"
    )
