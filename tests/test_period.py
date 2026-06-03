"""Tests for previous calendar week reporting window."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from src.utils import (
    apify_threads_topic_date_bounds,
    period_bounds,
    previous_calendar_week_bounds,
)


def test_previous_week_when_run_on_monday() -> None:
    """Запуск у понеділок 9 червня → період 2–8 червня."""
    ref = datetime(2025, 6, 9, 6, 0, tzinfo=ZoneInfo("Europe/Kyiv"))
    start, end = previous_calendar_week_bounds(ref, "Europe/Kyiv")
    assert start.astimezone(ZoneInfo("Europe/Kyiv")).date().isoformat() == "2025-06-02"
    assert end.astimezone(ZoneInfo("Europe/Kyiv")).date().isoformat() == "2025-06-08"


def test_previous_week_when_run_on_wednesday() -> None:
    """Запуск у середину тижня все одно бере минулий повний тиждень."""
    ref = datetime(2025, 6, 11, 12, 0, tzinfo=ZoneInfo("Europe/Kyiv"))
    start, end = previous_calendar_week_bounds(ref, "Europe/Kyiv")
    assert start.astimezone(ZoneInfo("Europe/Kyiv")).date().isoformat() == "2025-06-02"
    assert end.astimezone(ZoneInfo("Europe/Kyiv")).date().isoformat() == "2025-06-08"


def test_apify_dates_match_previous_week() -> None:
    ref = datetime(2025, 6, 9, 6, 0, tzinfo=ZoneInfo("Europe/Kyiv"))
    after_date, before_date = apify_threads_topic_date_bounds(
        reference=ref,
        timezone_name="Europe/Kyiv",
    )
    assert after_date == "2025-06-02"
    assert before_date == "2025-06-08"
    assert after_date <= before_date


def test_period_bounds_alias() -> None:
    ref = datetime(2025, 6, 9, 6, 0, tzinfo=ZoneInfo("Europe/Kyiv"))
    start, end = period_bounds(7, reference=ref, timezone_name="Europe/Kyiv")
    assert start == previous_calendar_week_bounds(ref, "Europe/Kyiv")[0]
    assert end == previous_calendar_week_bounds(ref, "Europe/Kyiv")[1]
