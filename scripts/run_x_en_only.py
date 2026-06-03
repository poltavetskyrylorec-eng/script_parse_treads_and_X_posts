#!/usr/bin/env python3
"""Окремий прогін каналу English X (Twitter, US)."""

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
        print(
            "Увімкніть ENABLE_X_EN=true та APIFY_TWITTER_ACTOR_ID у .env",
        )
        return 1
    runner = ApifyRunner(settings.apify_token)
    report = run_weekly_channel(channel, settings, runner, dry_run=settings.dry_run)
    logger.info("Done: %s", report)
    return 0 if report.get("claude_ok", settings.dry_run) else 1


if __name__ == "__main__":
    raise SystemExit(main())
