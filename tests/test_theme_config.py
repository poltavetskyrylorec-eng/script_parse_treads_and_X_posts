"""Theme blocks loaded from config/theme_blocks.yaml."""

from __future__ import annotations

from src.theme_config import (
    x_profile_labels,
    x_theme_block_by_query,
    x_theme_blocks,
)


def test_x_en_theme_config_matches_sources() -> None:
    mapping = x_theme_block_by_query("x_en")
    assert mapping["GEO SEO AI search 2026"] == "AI/GEO"
    assert len(x_theme_blocks("x_en")) == 3
    assert len(x_profile_labels("x_en")) == 5


def test_x_ukr_theme_config() -> None:
    mapping = x_theme_block_by_query("x_ukr")
    assert mapping["ШІ"] == "AI/tech"
    assert len(x_theme_blocks("x_ukr")) == 4
