"""Threads EN channel configuration."""

from __future__ import annotations

from src.channels import threads_en_channel
from src.claude_analyzer import _THREADS_PROMPTS_BY_CHANNEL
from src.settings import get_settings


def test_threads_en_channel_enabled_flag(monkeypatch) -> None:
    monkeypatch.setenv("ENABLE_THREADS_EN", "true")
    get_settings.cache_clear()
    settings = get_settings()
    ch = threads_en_channel(settings)
    assert ch.channel_id == "threads_en"
    assert ch.enabled is True
    get_settings.cache_clear()
    assert ch.sources_queries_key == "threads_topics_en"
    assert ch.sources_profiles_key == "threads_profiles_en"
    assert ch.platform == "threads"


def test_threads_en_prompts_registered() -> None:
    topics, profiles, final = _THREADS_PROMPTS_BY_CHANNEL["threads_en"]
    assert topics.endswith("_en.md")
    assert profiles.endswith("_en.md")
    assert final.endswith("_en.md")
