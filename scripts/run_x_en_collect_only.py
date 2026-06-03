#!/usr/bin/env python3
"""Збір постів X EN без Claude — Apify + selected_posts_x_en."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.apify_runner import ApifyRunner
from src.channels import x_en_channel
from src.logger import setup_logging
from src.pipeline import run_weekly_channel
from src.settings import get_settings


def main() -> int:
    settings = get_settings()
    logger = setup_logging(settings.log_level)
    channel = x_en_channel(settings)
    if not channel.enabled:
        print("ENABLE_X_EN=true та APIFY_TWITTER_ACTOR_ID у .env")
        return 1

    runner = ApifyRunner(settings.apify_token)
    report = run_weekly_channel(
        channel,
        settings,
        runner,
        dry_run=settings.dry_run,
        collect_only=True,
    )

    print("\n" + "=" * 50)
    print("X EN — COLLECT ONLY (без Claude)")
    print("=" * 50)
    print(
        f"3 теми + 5 профілів × топ-{settings.x_top_posts_per_topic} "
        f"| {settings.x_days_back} дн. | lang=en",
    )
    print(f"Raw:   {report.get('raw_total', 0)}")
    print(f"Dedup: {report.get('dedup_total', 0)}")
    print(
        f"Sheet: {report.get('topics_posts_claude', 0)} -> "
        f"{channel.sheets.selected_posts}",
    )
    print("=" * 50 + "\n")

    logger.info("Done: %s", report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
