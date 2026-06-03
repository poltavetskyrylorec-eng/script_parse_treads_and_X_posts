"""Parse Claude final report into 11 sheet columns."""

from __future__ import annotations

import re

SUMMARY_SECTION_COUNT = 11

SECTION_MARKER_RE = re.compile(r"^<<<SECTION:(\d{2})>>>\s*$", re.MULTILINE)

# Column headers (must match weekly_final_synthesis.md order)
SUMMARY_SECTION_HEADERS: list[str] = [
    "01_executive_summary",
    "02_main_trends",
    "03_top_news_hooks",
    "04_post_formats",
    "05_best_hooks",
    "06_emotions_engagement",
    "07_topics_for_dabud",
    "08_topics_avoid",
    "09_post_ideas_10",
    "10_post_templates_5",
    "11_agent_conclusion",
]

SUMMARY_SECTION_TITLES_UA: list[str] = [
    "Короткий executive summary тижня",
    "Головні тренди",
    "Найсильніші інфоприводи тижня",
    "Формати постів, що спрацювали",
    "Найсильніші хуки",
    "Емоції та тригери engagement",
    "Теми для контенту dabud.ai",
    "Теми обережно / не чіпати",
    "10 ідей для постів",
    "5 шаблонів структури поста",
    "Висновок для агента",
]


def empty_sections() -> list[str]:
    return [""] * SUMMARY_SECTION_COUNT


def parse_summary_sections(text: str) -> list[str]:
    """
    Split Claude output into 11 sections using <<<SECTION:NN>>> markers.

    Falls back to numbered markdown headings, then whole text in section 1.
    """
    if not text or not text.strip():
        return empty_sections()

    by_marker = _parse_by_markers(text)
    if by_marker is not None:
        return by_marker

    by_headings = _parse_by_numbered_headings(text)
    if by_headings is not None:
        return by_headings

    sections = empty_sections()
    sections[0] = text.strip()
    return sections


def _parse_by_markers(text: str) -> list[str] | None:
    matches = list(SECTION_MARKER_RE.finditer(text))
    if len(matches) < SUMMARY_SECTION_COUNT:
        return None

    sections = empty_sections()
    for idx, match in enumerate(matches[:SUMMARY_SECTION_COUNT]):
        start = match.end()
        end = (
            matches[idx + 1].start()
            if idx + 1 < len(matches)
            else len(text)
        )
        section_num = int(match.group(1))
        if 1 <= section_num <= SUMMARY_SECTION_COUNT:
            sections[section_num - 1] = text[start:end].strip()

    if not any(sections):
        return None
    return sections


def _parse_by_numbered_headings(text: str) -> list[str] | None:
    """Fallback: lines like '1. **Title**' or '## 1.'"""
    pattern = re.compile(
        r"^\s*(?:#{1,3}\s*)?(\d{1,2})[\.\)]\s+\*?\*?(.+?)\*?\*?\s*$",
        re.MULTILINE,
    )
    matches = list(pattern.finditer(text))
    if len(matches) < 5:
        return None

    sections = empty_sections()
    for idx, match in enumerate(matches):
        num = int(match.group(1))
        if num < 1 or num > SUMMARY_SECTION_COUNT:
            continue
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections[num - 1] = body

    if sum(1 for s in sections if s) < 3:
        return None
    return sections
