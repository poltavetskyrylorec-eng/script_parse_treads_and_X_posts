"""English X channel configuration."""

from __future__ import annotations

from src.channels import x_en_channel
from src.claude_analyzer import _X_WEEKLY_PROMPT_BY_CHANNEL
from src.theme_config import x_theme_block_by_query
from src.settings import get_settings


def test_x_en_channel_config(monkeypatch) -> None:
    monkeypatch.setenv("ENABLE_X_EN", "true")
    monkeypatch.setenv("APIFY_TWITTER_ACTOR_ID", "61RPP7dywgiy0JPD0")
    get_settings.cache_clear()
    settings = get_settings()
    ch = x_en_channel(settings)
    assert ch.channel_id == "x_en"
    assert ch.enabled is True
    assert ch.sources_queries_key == "twitter_x_en"
    assert ch.platform == "twitter_x"
    assert ch.has_profile_source is True
    assert ch.sources_profiles_key == "twitter_x_profiles_en"
    mapping = x_theme_block_by_query("x_en")
    assert len(mapping) == 3
    assert mapping["GEO SEO AI search 2026"] == "AI/GEO"
    get_settings.cache_clear()


def test_x_en_prompt_registered() -> None:
    assert _X_WEEKLY_PROMPT_BY_CHANNEL["x_en"] == "weekly_x_analysis_en.md"
