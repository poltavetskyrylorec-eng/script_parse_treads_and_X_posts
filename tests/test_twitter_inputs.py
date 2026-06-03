"""Tests for Twitter/X Apify input builder (apidojo Tweet Scraper V2)."""

from __future__ import annotations

from src.utils import (
    apify_twitter_date_bounds,
    build_twitter_x_handles_run_inputs,
    build_twitter_x_run_inputs,
    resolve_twitter_handles,
)


def test_build_twitter_x_run_inputs_apidojo_schema() -> None:
    actor_env, run_inputs = build_twitter_x_run_inputs(
        max_posts_per_query=40,
        days_back=30,
        content_language="uk",
        sources_key="twitter_x_ukr",
    )
    assert actor_env == "APIFY_TWITTER_ACTOR_ID"
    assert len(run_inputs) == 1
    run_input = run_inputs[0]
    assert len(run_input["searchTerms"]) == 10
    assert run_input["searchTerms"][0].endswith("-filter:replies")
    assert "ШІ" in run_input["searchTerms"][0] or run_input["searchTerms"][0].startswith("ШІ")
    assert run_input["maxItems"] == 400
    assert run_input["sort"] == "Top"
    assert run_input["tweetLanguage"] == "uk"
    assert run_input["includeSearchTerms"] is True
    assert run_input["start"]
    assert run_input["end"]
    assert run_input["startUrls"] == []
    assert run_input["twitterHandles"] == []


def test_apify_twitter_date_bounds_30_days() -> None:
    since, until = apify_twitter_date_bounds(
        30,
        reference=__import__("datetime").datetime(2026, 6, 15, 12, 0, 0),
        timezone_name="Europe/Kyiv",
    )
    assert since == "2026-05-16"
    assert until == "2026-06-15"


def test_build_twitter_x_run_inputs_en() -> None:
    _, run_inputs = build_twitter_x_run_inputs(
        max_posts_per_query=40,
        days_back=30,
        content_language="en",
        sources_key="twitter_x_en",
    )
    run_input = run_inputs[0]
    assert len(run_input["searchTerms"]) == 3
    assert run_input["tweetLanguage"] == "en"
    assert "GEO SEO AI search 2026 -filter:replies" in run_input["searchTerms"]


def test_resolve_twitter_handles_from_urls() -> None:
    urls = [
        "https://x.com/katebour?s=21",
        "https://x.com/alexhormozi",
    ]
    assert resolve_twitter_handles(urls) == ["katebour", "alexhormozi"]


def test_build_twitter_x_handles_run_inputs() -> None:
    _, run_inputs = build_twitter_x_handles_run_inputs(
        max_posts_per_handle=40,
        profiles_key="twitter_x_profiles_en",
    )
    run_input = run_inputs[0]
    assert len(run_input["twitterHandles"]) == 5
    assert "peeplaja" in run_input["twitterHandles"]
    assert run_input["searchTerms"] == []
    assert run_input["tweetLanguage"] == "en"
