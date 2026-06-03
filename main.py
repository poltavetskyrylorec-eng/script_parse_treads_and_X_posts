#!/usr/bin/env python3
"""Weekly social trends parser — multi-channel entry point."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.apify_runner import ApifyRunner
from src.channels import active_channels, all_channels
from src.google_sheets import GoogleSheetsClient
from src.logger import setup_logging
from src.pipeline import run_weekly_channel
from src.settings import get_settings
from src.utils import period_date_labels, utc_now


def main() -> int:
    settings = get_settings()
    logger = setup_logging(settings.log_level)
    period_from, period_to = period_date_labels(settings.report_timezone)

    logger.info("Starting weekly social trends parser (multi-channel)")
    logger.info(
        "Reporting period (previous calendar week, %s): %s — %s | dry_run=%s",
        settings.report_timezone,
        period_from.isoformat(),
        period_to.isoformat(),
        settings.dry_run,
    )

    if not settings.dry_run:
        GoogleSheetsClient(settings).ensure_all_channel_sheets_exist(
            [ch.sheets for ch in all_channels(settings)],
        )

    runner = ApifyRunner(settings.apify_token)
    channels = active_channels(settings)
    if not channels:
        logger.error("No active channels — enable APIFY_TWITTER_ACTOR_ID or EN flags")
        return 1

    reports: list[dict] = []
    for channel in channels:
        try:
            report = run_weekly_channel(
                channel,
                settings,
                runner,
                dry_run=settings.dry_run,
            )
            reports.append(report)
        except NotImplementedError as exc:
            logger.warning("Skip %s: %s", channel.channel_id, exc)
        except Exception as exc:
            logger.exception("Channel %s failed: %s", channel.channel_id, exc)
            reports.append(
                {
                    "channel_id": channel.channel_id,
                    "label": channel.label,
                    "claude_ok": False,
                    "error": str(exc),
                },
            )

    _print_report(reports, dry_run=settings.dry_run)
    failed = [
        r
        for r in reports
        if r.get("error")
        or (
            not settings.dry_run
            and r.get("claude_attempted")
            and not r.get("claude_ok")
        )
    ]
    return 1 if failed else 0


def _print_report(reports: list[dict], *, dry_run: bool) -> None:
    print("\n" + "=" * 60)
    print("WEEKLY SOCIAL TRENDS — MULTI-CHANNEL REPORT")
    print("=" * 60)
    print(f"Run at (UTC): {utc_now().isoformat()}")
    for report in reports:
        print(f"\n--- {report.get('label', report.get('channel_id'))} ---")
        if report.get("error"):
            print(f"  ERROR: {report['error']}")
            continue
        sheets = report.get("sheets")
        if sheets:
            print(f"  Sheets: {sheets.selected_posts} | {sheets.weekly_summary}")
        print(f"  Raw: {report.get('raw_total', 0)} | Dedup: {report.get('dedup_total', 0)}")
        print(
            f"  Claude: {report.get('topics_themes', 0)} themes, "
            f"{report.get('topics_posts_claude', 0)} topic posts, "
            f"{report.get('profiles_claude', 0)} profile posts",
        )
        if not dry_run:
            stages = report.get("claude_stages_label", "3-stage")
            status = f"OK ({stages})" if report.get("claude_ok") else "errors/fallback"
            print(f"  Summary: {status}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
