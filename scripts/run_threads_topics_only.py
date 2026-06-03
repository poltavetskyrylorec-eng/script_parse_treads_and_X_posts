#!/usr/bin/env python3
"""Окремий запуск Threads topics/search (без profiles і Claude)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.apify_runner import ApifyRunner
from src.deduplicator import deduplicate_posts
from src.channels import threads_ukr_channel
from src.google_sheets import GoogleSheetsClient
from src.logger import setup_logging
from src.normalizer import normalize_raw_posts
from src.post_selection import top_posts_per_topic
from src.providers.threads_topics import fetch_threads_topics
from src.scoring import apply_scores, sort_by_popularity
from src.settings import get_settings
from src.utils import period_bounds, period_date_labels


def main() -> int:
    settings = get_settings()
    logger = setup_logging(settings.log_level)
    period_start, period_end = period_bounds(
        settings.days_back,
        timezone_name=settings.report_timezone,
    )
    period_from, period_to = period_date_labels(settings.report_timezone)

    logger.info("Threads topics only | period %s — %s", period_from, period_to)

    runner = ApifyRunner(settings.apify_token)
    raw_topics = fetch_threads_topics(settings, runner)
    logger.info("Raw topic posts: %d", len(raw_topics))

    normalized = normalize_raw_posts(raw_topics, period_start, period_end)
    deduped = deduplicate_posts(normalized)
    scored = sort_by_popularity(apply_scores(deduped))

    print(f"\nTopics run: raw={len(raw_topics)} normalized={len(normalized)} dedup={len(scored)}")
    for idx, post in enumerate(scored[:10], start=1):
        print(f"  {idx}. [{post.popularity_score:.1f}] {post.post_url or post.id}")

    if settings.dry_run:
        print("DRY_RUN=true — Sheets skip")
        return 0

    if scored:
        topics_for_sheet = top_posts_per_topic(
            scored,
            per_topic=settings.top_posts_per_topic,
        )
        selected = [p for posts in topics_for_sheet.values() for p in posts]
        sheets = GoogleSheetsClient(settings, threads_ukr_channel(settings).sheets)
        sheets.ensure_sheets_exist()
        sheets.append_selected_posts(selected)
        print(f"Appended to Sheets: {len(selected)} selected topic posts")
    else:
        print("No posts to write to Sheets.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
