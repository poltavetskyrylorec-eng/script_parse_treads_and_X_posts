"""Theme blocks and profile labels for X Claude prompts (from config/theme_blocks.yaml)."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from src.utils import CONFIG_DIR, load_yaml

_THEME_BLOCKS_PATH = CONFIG_DIR / "theme_blocks.yaml"


@lru_cache
def _load_theme_config() -> dict[str, Any]:
    return load_yaml(_THEME_BLOCKS_PATH)


def x_theme_block_by_query(channel_id: str) -> dict[str, str]:
    """Map search_query from sources.yaml → theme block name."""
    section = _load_theme_config().get(channel_id, {})
    raw = section.get("query_to_block", {})
    return {str(k): str(v) for k, v in raw.items()}


def x_theme_blocks(channel_id: str) -> list[dict[str, object]]:
    """Block metadata for Claude JSON payload."""
    section = _load_theme_config().get(channel_id, {})
    blocks = section.get("blocks", [])
    return list(blocks) if isinstance(blocks, list) else []


def x_profile_labels(channel_id: str) -> dict[str, str]:
    """Handle → human label for EN X profiles."""
    section = _load_theme_config().get(channel_id, {})
    raw = section.get("profile_labels", {})
    return {str(k).lower(): str(v) for k, v in raw.items()}


def x_profile_labels_display(channel_id: str) -> list[str]:
    """Ordered display names for tracked profiles (config order)."""
    return list(x_profile_labels(channel_id).values())
