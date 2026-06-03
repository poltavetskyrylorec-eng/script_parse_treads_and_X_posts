#!/usr/bin/env python3
"""Перезапуск Claude з листа selected_posts каналу (без Apify)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.channels import (
    threads_en_channel,
    threads_ukr_channel,
    x_en_channel,
    x_ukr_channel,
)
from src.claude_analyzer import ClaudeAnalyzer
from src.google_sheets import GoogleSheetsClient
from src.post_selection import (
    select_profiles_for_channel,
    split_posts_for_analysis,
    top_posts_per_topic,
)
from src.settings import get_settings
from src.utils import (
    load_sources_config,
    period_bounds_for_platform,
    period_date_labels,
    rolling_period_bounds,
)

CHANNELS: dict[str, callable] = {
    "threads_ukr": threads_ukr_channel,
    "threads_en": threads_en_channel,
    "x_ukr": x_ukr_channel,
    "x_en": x_en_channel,
}


def _resolve_channel(channel_id: str):
    factory = CHANNELS.get(channel_id)
    if factory is None:
        raise SystemExit(
            f"Невідомий канал: {channel_id}. Доступні: {', '.join(CHANNELS)}",
        )
    settings = get_settings()
    channel = factory(settings)
    if not channel.enabled:
        if channel_id == "x_ukr":
            raise SystemExit("X UKR вимкнено: встановіть APIFY_TWITTER_ACTOR_ID у .env")
        if channel_id == "threads_en":
            raise SystemExit("Threads EN вимкнено: ENABLE_THREADS_EN=true у .env")
        if channel_id == "x_en":
            raise SystemExit(
                "X EN вимкнено: ENABLE_X_EN=true та APIFY_TWITTER_ACTOR_ID у .env",
            )
    return settings, channel


def main() -> int:
    parser = argparse.ArgumentParser(description="Перезапуск Claude з Google Sheets")
    parser.add_argument(
        "--channel",
        choices=list(CHANNELS),
        default="threads_ukr",
        help="threads_ukr | threads_en (3×) | x_ukr | x_en (1× Claude)",
    )
    args = parser.parse_args()

    settings, channel = _resolve_channel(args.channel)
    period_start, period_end = period_bounds_for_platform(
        channel.platform,
        days_back=settings.days_back,
        x_days_back=settings.x_days_back,
        timezone_name=settings.report_timezone,
    )
    if channel.platform == "twitter_x":
        x_start, x_end = rolling_period_bounds(
            settings.x_days_back,
            timezone_name=settings.report_timezone,
        )
        from zoneinfo import ZoneInfo

        tz = ZoneInfo(settings.report_timezone)
        period_from = x_start.astimezone(tz).date()
        period_to = x_end.astimezone(tz).date()
    else:
        period_from, period_to = period_date_labels(settings.report_timezone)

    client = GoogleSheetsClient(settings, channel.sheets)
    posts = client.load_selected_posts(
        platform=channel.platform,
        topic_queries_key=channel.sources_queries_key,
        profiles_key=channel.sources_profiles_key,
    )
    if not posts:
        print(
            f"Немає рядків на {channel.sheets.selected_posts}. "
            "Спочатку: python main.py або run_x_ukr_only.py",
        )
        return 1

    profile_posts, topic_posts = split_posts_for_analysis(posts)
    queries = [
        str(q) for q in load_sources_config().get(channel.sources_queries_key, [])
    ]
    topics_for_claude = top_posts_per_topic(
        topic_posts,
        per_topic=settings.top_posts_per_topic,
        configured_queries=queries,
    )
    if channel.has_profile_source:
        profiles_for_claude = select_profiles_for_channel(
            profile_posts,
            settings,
            channel_id=channel.channel_id,
            sources_profiles_key=channel.sources_profiles_key,
        )
    else:
        profiles_for_claude = []

    print(
        f"Channel: {channel.label} | Claude: {channel.claude_stages_label}\n"
        f"Sheet: {channel.sheets.selected_posts}\n"
        f"Loaded {len(posts)} | topics: "
        f"{sum(len(v) for v in topics_for_claude.values())} "
        f"| profiles: {len(profiles_for_claude)} | {period_from}-{period_to}",
    )

    analyzer = ClaudeAnalyzer(settings)
    weekly = analyzer.analyze_weekly(
        profiles_for_claude,
        topics_for_claude,
        period_start,
        period_end,
        total_posts_in_pipeline=len(posts),
        channel_label=channel.label,
        skip_profiles_stage=not channel.has_profile_source,
        platform=channel.platform,
        channel_id=channel.channel_id,
    )
    client.ensure_sheets_exist()
    client.append_weekly_summary(weekly)

    print("Success:", weekly.success)
    print("Sections parsed:", sum(1 for s in weekly.summary_sections if s.strip()), "/ 11")
    return 0 if weekly.success else 1


if __name__ == "__main__":
    raise SystemExit(main())
