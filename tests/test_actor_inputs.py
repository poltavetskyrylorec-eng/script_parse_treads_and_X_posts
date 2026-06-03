"""Tests for Apify actor input builders."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from src.utils import (
    apify_threads_topic_date_bounds,
    build_threads_profiles_input,
    build_threads_topic_run_inputs,
    resolve_threads_usernames,
)


def test_resolve_usernames_from_urls() -> None:
    urls = [
        "https://www.threads.com/@gorokhovsky?hl=uk",
        "https://www.threads.com/@macpaw",
    ]
    assert resolve_threads_usernames(urls) == ["gorokhovsky", "macpaw"]


def test_resolve_usernames_from_handles() -> None:
    assert resolve_threads_usernames(["@klopotenko", "doucommunity"]) == [
        "klopotenko",
        "doucommunity",
    ]


def test_build_threads_profiles_input_schema() -> None:
    _, run_input = build_threads_profiles_input(max_posts_per_profile=25)
    assert "usernames" in run_input
    assert isinstance(run_input["usernames"], list)
    assert len(run_input["usernames"]) >= 1
    assert run_input["maxPostsPerProfile"] == 25
    assert run_input["includeProfileInfo"] is True
    assert run_input["proxyConfiguration"]["useApifyProxy"] is True


def test_build_threads_topic_run_inputs_schema() -> None:
    ref = datetime(2025, 6, 9, 6, 0, tzinfo=ZoneInfo("Europe/Kyiv"))
    _, run_inputs = build_threads_topic_run_inputs(
        max_posts=50,
        timezone_name="Europe/Kyiv",
        reference=ref,
    )
    assert len(run_inputs) == 7
    first = run_inputs[0]
    assert first["maxPosts"] == 50
    assert first["searchQuery"]
    assert first["sort"] == "top"
    assert first["after"] == "2025-06-02"
    assert first["before"] == "2025-06-08"
    after_date, before_date = apify_threads_topic_date_bounds(
        reference=ref,
        timezone_name="Europe/Kyiv",
    )
    assert first["after"] == after_date
    assert first["before"] == before_date


def test_build_threads_en_sources() -> None:
    _, profiles_input = build_threads_profiles_input(
        10,
        profiles_key="threads_profiles_en",
    )
    assert len(profiles_input["usernames"]) == 5
    assert "gregisenberg" in profiles_input["usernames"]
    assert "logankilpatrick" in profiles_input["usernames"]

    _, topic_inputs = build_threads_topic_run_inputs(
        20,
        topics_key="threads_topics_en",
        timezone_name="Europe/Kyiv",
        reference=datetime(2025, 6, 9, 6, 0, tzinfo=ZoneInfo("Europe/Kyiv")),
    )
    assert len(topic_inputs) == 3
    assert "AI search" in topic_inputs[0]["searchQuery"]
