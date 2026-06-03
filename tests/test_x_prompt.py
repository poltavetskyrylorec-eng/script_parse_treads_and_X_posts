"""Smoke tests for X (Twitter) weekly Claude prompt."""

from __future__ import annotations

from src.claude_analyzer import X_WEEKLY_PROMPT, X_WEEKLY_PROMPT_EN
from src.utils import prompts_dir


def test_weekly_x_prompt_exists_and_has_sections() -> None:
    path = prompts_dir() / X_WEEKLY_PROMPT
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "Twitter" in text or "X (" in text
    assert "<<<SECTION:01>>>" in text
    assert "<<<SECTION:11>>>" in text
    assert "dabud.ai" in text
    assert "10 тематичних" in text or "10 запитів" in text
    assert "AI/tech" in text
    assert "30 днів" in text


def test_weekly_x_prompt_en_exists() -> None:
    path = prompts_dir() / X_WEEKLY_PROMPT_EN
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "<<<SECTION:11>>>" in text
    assert "twitterHandles" in text
    assert "українською" in text
    assert "alexhormozi" in text
    assert "GEO SEO AI search 2026" in text
