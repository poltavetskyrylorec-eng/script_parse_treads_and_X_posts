#!/usr/bin/env python3
"""Inspect weekly_summary sheet — 11 section columns per channel."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.channels import (
    threads_en_channel,
    threads_ukr_channel,
    x_en_channel,
    x_ukr_channel,
)
from src.google_sheets import GoogleSheetsClient, SUMMARY_HEADERS
from src.settings import get_settings
from src.summary_sections import SUMMARY_SECTION_COUNT, SUMMARY_SECTION_TITLES_UA

CHANNELS = {
    "threads_ukr": threads_ukr_channel,
    "threads_en": threads_en_channel,
    "x_ukr": x_ukr_channel,
    "x_en": x_en_channel,
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--channel",
        choices=list(CHANNELS),
        default="threads_ukr",
    )
    args = parser.parse_args()

    settings = get_settings()
    channel = CHANNELS[args.channel](settings)
    client = GoogleSheetsClient(settings, channel.sheets)
    sheet = channel.sheets.weekly_summary
    last_col = chr(ord("A") + len(SUMMARY_HEADERS) - 1)

    result = client._execute(
        client._service.spreadsheets()
        .values()
        .get(
            spreadsheetId=client._spreadsheet_id,
            range=f"{sheet}!A1:{last_col}",
            valueRenderOption="FORMATTED_VALUE",
        ),
    )
    rows = result.get("values", [])
    if not rows:
        print(f"Sheet {sheet} is empty")
        return

    header = rows[0]
    print(f"Channel: {channel.label} | sheet: {sheet}")
    print("Header columns:", len(header))
    print("Expected:", len(SUMMARY_HEADERS))
    print("Total rows (incl header):", len(rows))
    print()

    for idx, row in enumerate(rows[1:], start=2):
        padded = row + [""] * (len(SUMMARY_HEADERS) - len(row))
        filled = 0
        for i in range(SUMMARY_SECTION_COUNT):
            text = padded[i] if i < len(padded) else ""
            if text and str(text).strip():
                filled += 1
        print("=" * 60)
        print(f"Row {idx}")
        print(f"  sections filled: {filled}/{SUMMARY_SECTION_COUNT}")
        for i in range(SUMMARY_SECTION_COUNT):
            text = str(padded[i] if i < len(padded) else "")
            print(
                f"  [{i + 1}] {SUMMARY_SECTION_TITLES_UA[i][:40]}: "
                f"{len(text)} chars",
            )


if __name__ == "__main__":
    main()
