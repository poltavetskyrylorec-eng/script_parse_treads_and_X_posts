"""Tests for Claude summary section parsing."""

from __future__ import annotations

from src.summary_sections import (
    SUMMARY_SECTION_COUNT,
    parse_summary_sections,
)


def test_parse_by_markers() -> None:
    text = "\n".join(
        f"<<<SECTION:{i:02d}>>>\nТекст розділу {i}."
        for i in range(1, SUMMARY_SECTION_COUNT + 1)
    )
    sections = parse_summary_sections(text)
    assert len(sections) == SUMMARY_SECTION_COUNT
    assert "Текст розділу 5." in sections[4]
    assert "Текст розділу 11." in sections[10]


def test_fallback_whole_text_in_first() -> None:
    sections = parse_summary_sections("Просто текст без маркерів.")
    assert sections[0].startswith("Просто текст")
    assert sections[1] == ""
