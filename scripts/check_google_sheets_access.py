#!/usr/bin/env python3
"""Міні-перевірка доступу service account до Google Sheets."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.channels import all_channels
from src.google_sheets import GoogleSheetsClient
from src.settings import get_settings


def main() -> int:
    settings = get_settings()
    email = settings.get_service_account_info().get("client_email", "")
    print(f"Service account: {email}")
    print(f"Spreadsheet ID:  {settings.google_sheets_spreadsheet_id}")

    client = GoogleSheetsClient(settings)

    meta = client._execute(
        client._service.spreadsheets().get(
            spreadsheetId=client._spreadsheet_id,
        ),
    )
    title = meta.get("properties", {}).get("title", "(no title)")
    sheet_titles = [
        s["properties"]["title"] for s in meta.get("sheets", [])
    ]
    print(f"Spreadsheet title: {title}")
    print(f"Existing sheets ({len(sheet_titles)}): {', '.join(sheet_titles)}")

    client.ensure_all_channel_sheets_exist(
        [ch.sheets for ch in all_channels(settings)],
    )
    print("ensure_all_channel_sheets_exist(): OK")

    test_sheet = settings.google_sheet_threads_ukr_weekly_summary
    test_row = ["Mini test: Google Sheets write OK"] + [""] * 10
    client._append_rows(test_sheet, [test_row])
    print(f"Test append to '{test_sheet}': OK")

    print("\nSUCCESS: доступ до таблиці є (read + create sheets + append).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
