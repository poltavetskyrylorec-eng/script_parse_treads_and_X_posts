"""Run weekly analysis for one channel (Threads UKR, X UKR, …)."""

from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from src.apify_runner import ApifyRunner
from src.channels import AnalysisChannel
from src.claude_analyzer import ClaudeAnalyzer
from src.deduplicator import deduplicate_posts
from src.google_sheets import GoogleSheetsClient
from src.models import RawPost
from src.normalizer import normalize_raw_posts
from src.post_selection import (
    collect_selected_posts_for_sheet,
    select_profiles_for_channel,
    split_posts_for_analysis,
    top_posts_per_topic,
)
from src.providers.threads_profiles import fetch_threads_profiles
from src.providers.threads_topics import fetch_threads_topics
from src.providers.twitter_x import fetch_twitter_x_en, fetch_twitter_x_ukr
from src.scoring import apply_scores, sort_by_popularity
from src.settings import Settings
from src.x_post_filters import filter_x_en_posts, filter_x_ukr_posts
from src.utils import (
    load_sources_config,
    period_bounds_for_platform,
    period_date_labels,
    rolling_period_bounds,
)

logger = logging.getLogger(__name__)


def fetch_raw_posts_for_channel(
    channel: AnalysisChannel,
    settings: Settings,
    runner: ApifyRunner,
) -> list[RawPost]:
    if channel.channel_id == "threads_ukr":
        profiles = fetch_threads_profiles(settings, runner)
        topics = fetch_threads_topics(settings, runner)
        return profiles + topics
    if channel.channel_id == "threads_en":
        profiles = fetch_threads_profiles(
            settings,
            runner,
            profiles_key=channel.sources_profiles_key,
            channel_label="Threads EN profiles",
        )
        topics = fetch_threads_topics(
            settings,
            runner,
            topics_key=channel.sources_queries_key,
            channel_label="Threads EN topics",
        )
        return profiles + topics
    if channel.channel_id == "x_ukr":
        return fetch_twitter_x_ukr(settings, runner)
    if channel.channel_id == "x_en":
        return fetch_twitter_x_en(settings, runner)
    raise NotImplementedError(f"Channel not implemented: {channel.channel_id}")


def run_weekly_channel(
    channel: AnalysisChannel,
    settings: Settings,
    runner: ApifyRunner,
    *,
    dry_run: bool,
    collect_only: bool = False,
) -> dict[str, object]:
    """Collect, analyze, and persist one channel. Returns report metrics."""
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
        tz = ZoneInfo(settings.report_timezone)
        period_from = x_start.astimezone(tz).date()
        period_to = x_end.astimezone(tz).date()
    else:
        period_from, period_to = period_date_labels(settings.report_timezone)

    logger.info(
        "=== Channel: %s (%s) | period %s — %s ===",
        channel.label,
        channel.channel_id,
        period_from,
        period_to,
    )

    raw_posts = fetch_raw_posts_for_channel(channel, settings, runner)
    logger.info("Raw posts [%s]: %d", channel.channel_id, len(raw_posts))

    normalized = normalize_raw_posts(raw_posts, period_start, period_end)
    deduped = deduplicate_posts(normalized)
    scored = sort_by_popularity(apply_scores(deduped))
    if channel.channel_id == "x_ukr":
        scored = filter_x_ukr_posts(scored, settings)
    elif channel.channel_id == "x_en":
        scored = filter_x_en_posts(scored, settings)

    per_topic = (
        settings.x_top_posts_per_topic
        if channel.platform == "twitter_x"
        else settings.top_posts_per_topic
    )

    profile_posts, topic_posts = split_posts_for_analysis(scored)
    queries = [
        str(q) for q in load_sources_config().get(channel.sources_queries_key, [])
    ]
    topics_for_claude = top_posts_per_topic(
        topic_posts,
        per_topic=per_topic,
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

    summary_saved = False
    claude_ok = False
    claude_attempted = False

    if dry_run:
        logger.info("DRY_RUN — skip Sheets/Claude for %s", channel.channel_id)
    else:
        sheets = GoogleSheetsClient(settings, channel.sheets)
        sheets.ensure_sheets_exist()
        selected = collect_selected_posts_for_sheet(
            topics_for_claude,
            profiles_for_claude,
        )
        sheets.append_selected_posts(selected)
        logger.info(
            "Saved %d posts to %s",
            len(selected),
            channel.sheets.selected_posts,
        )

        if collect_only:
            logger.info("collect_only — skip Claude for %s", channel.channel_id)
        else:
            claude_attempted = True
            analyzer = ClaudeAnalyzer(settings)
            weekly = analyzer.analyze_weekly(
                profiles_for_claude,
                topics_for_claude,
                period_start,
                period_end,
                total_posts_in_pipeline=len(deduped),
                channel_label=channel.label,
                skip_profiles_stage=not channel.has_profile_source,
                platform=channel.platform,
                channel_id=channel.channel_id,
            )
            sheets.append_weekly_summary(weekly)
            summary_saved = weekly.success
            claude_ok = weekly.success and bool(weekly.summary_text)

    return {
        "channel_id": channel.channel_id,
        "label": channel.label,
        "platform": channel.platform,
        "claude_stages_label": channel.claude_stages_label,
        "sheets": channel.sheets,
        "raw_total": len(raw_posts),
        "dedup_total": len(deduped),
        "topics_themes": len(topics_for_claude),
        "topics_posts_claude": sum(len(p) for p in topics_for_claude.values()),
        "profiles_claude": len(profiles_for_claude),
        "top_posts": scored[:10],
        "summary_saved": summary_saved,
        "claude_attempted": claude_attempted,
        "claude_ok": claude_ok,
    }
