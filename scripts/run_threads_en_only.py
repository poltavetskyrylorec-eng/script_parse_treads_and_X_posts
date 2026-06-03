#!/usr/bin/env python3
"""Окремий запуск каналу English Threads (US): Apify → Sheets → Claude."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.apify_runner import ApifyRunner
from src.channels import threads_en_channel
from src.logger import setup_logging
from src.pipeline import run_weekly_channel
from src.settings import get_settings


def main() -> int:
    settings = get_settings()
    if not settings.enable_threads_en:
        print(
            "ENABLE_THREADS_EN=false. Встановіть ENABLE_THREADS_EN=true у .env",
        )
        return 1

    channel = threads_en_channel(settings)
    logger = setup_logging(settings.log_level)
    runner = ApifyRunner(settings.apify_token)

    report = run_weekly_channel(
        channel,
        settings,
        runner,
        dry_run=settings.dry_run,
        collect_only=False,
    )
    logger.info("Done | channel=%s raw=%s", report["channel_id"], report["raw_total"])
    print(
        f"\n{report['label']}\n"
        f"  raw={report['raw_total']} dedup={report['dedup_total']}\n"
        f"  Claude topics posts={report['topics_posts_claude']} "
        f"profiles={report['profiles_claude']}\n"
        f"  summary_saved={report['summary_saved']}",
    )
    return 0 if report.get("claude_ok") or settings.dry_run else 1


if __name__ == "__main__":
    raise SystemExit(main())
