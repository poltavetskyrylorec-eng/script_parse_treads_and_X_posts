"""Google Sheets persistence with batch writes and retries."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from src.channels import SheetPair
from src.models import NormalizedPost, WeeklySummary
from src.post_selection import enrich_posts_reloaded_from_sheet
from src.settings import Settings
from src.summary_sections import (
    SUMMARY_SECTION_COUNT,
    SUMMARY_SECTION_TITLES_UA,
)

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

SELECTED_POSTS_HEADERS = [
    "пост",
    "посилання",
    "дата_публікації",
    "дата_парсингу",
    "тема_пошуку",
]

SUMMARY_HEADERS = SUMMARY_SECTION_TITLES_UA


def _is_retryable_http_error(exc: BaseException) -> bool:
    if not isinstance(exc, HttpError):
        return False
    status = getattr(exc, "status_code", None) or getattr(exc.resp, "status", None)
    try:
        code = int(status)
    except (TypeError, ValueError):
        return False
    return code == 429 or code >= 500


class GoogleSheetsClient:
    """Read/write spreadsheet data via Google Sheets API."""

    def __init__(
        self,
        settings: Settings,
        sheets: SheetPair | None = None,
    ) -> None:
        info = settings.get_service_account_info()
        credentials = Credentials.from_service_account_info(info, scopes=SCOPES)
        self._service = build("sheets", "v4", credentials=credentials, cache_discovery=False)
        self._spreadsheet_id = settings.google_sheets_spreadsheet_id
        self._settings = settings
        self._sheets = sheets or SheetPair(
            selected_posts=settings.google_sheet_threads_ukr_selected_posts,
            weekly_summary=settings.google_sheet_threads_ukr_weekly_summary,
        )

    def _service_account_email(self) -> str:
        return str(self._settings.get_service_account_info().get("client_email", ""))

    def ensure_sheets_exist(self) -> None:
        """Create required sheets for this channel if missing."""
        required = {
            self._sheets.selected_posts,
            self._sheets.weekly_summary,
        }
        try:
            meta = self._execute(
                self._service.spreadsheets().get(spreadsheetId=self._spreadsheet_id),
            )
        except HttpError as exc:
            if exc.resp.status == 403:
                email = self._service_account_email()
                raise PermissionError(
                    "Google Sheets 403: поділіться таблицею з service account "
                    f"({email}) як Editor і перевірте GOOGLE_SHEETS_SPREADSHEET_ID.",
                ) from exc
            raise
        existing = {s["properties"]["title"] for s in meta.get("sheets", [])}
        missing = required - existing
        if not missing:
            self._ensure_headers()
            return

        requests = [
            {"addSheet": {"properties": {"title": title}}}
            for title in sorted(missing)
        ]
        self._execute(
            self._service.spreadsheets().batchUpdate(
                spreadsheetId=self._spreadsheet_id,
                body={"requests": requests},
            ),
        )
        logger.info("Created missing sheets: %s", ", ".join(sorted(missing)))
        self._ensure_headers()

    def ensure_all_channel_sheets_exist(self, sheet_pairs: list[SheetPair]) -> None:
        """Create sheets for every configured channel (e.g. on first deploy)."""
        for pair in sheet_pairs:
            client = GoogleSheetsClient(self._settings, pair)
            client.ensure_sheets_exist()

    def _ensure_headers(self) -> None:
        mapping = {
            self._sheets.selected_posts: SELECTED_POSTS_HEADERS,
            self._sheets.weekly_summary: SUMMARY_HEADERS,
        }
        for sheet_name, headers in mapping.items():
            self._write_header_if_empty(sheet_name, headers)

    def _write_header_if_empty(self, sheet_name: str, headers: list[str]) -> None:
        range_name = f"{sheet_name}!A1"
        result = self._execute(
            self._service.spreadsheets()
            .values()
            .get(spreadsheetId=self._spreadsheet_id, range=range_name),
        )
        values = result.get("values", [])
        if not values:
            self._append_rows(sheet_name, [headers])

    def append_selected_posts(self, posts: list[NormalizedPost]) -> None:
        rows = [_selected_post_row(post) for post in posts]
        self._append_rows(self._sheets.selected_posts, rows)

    def append_weekly_summary(self, summary: WeeklySummary) -> None:
        sections = list(summary.summary_sections)
        while len(sections) < SUMMARY_SECTION_COUNT:
            sections.append("")
        sections = sections[:SUMMARY_SECTION_COUNT]
        self._append_rows(self._sheets.weekly_summary, [sections])

    def load_selected_posts(
        self,
        *,
        platform: str = "threads",
        topic_queries_key: str = "threads_topics",
        profiles_key: str = "threads_profiles",
    ) -> list[NormalizedPost]:
        sheet = self._sheets.selected_posts
        result = self._execute(
            self._service.spreadsheets()
            .values()
            .get(
                spreadsheetId=self._spreadsheet_id,
                range=f"{sheet}!A2:E",
                valueRenderOption="FORMATTED_VALUE",
            ),
        )
        posts: list[NormalizedPost] = []
        for row in result.get("values", []):
            if len(row) < 4:
                continue
            text, url, created_raw, scraped_raw = row[0], row[1], row[2], row[3]
            topic_from_sheet = row[4].strip() if len(row) > 4 and row[4] else None
            scraped = _parse_dt(scraped_raw) or datetime.now(timezone.utc)
            post_id = url or f"sheet-{hash(text)}-{scraped.isoformat()}"
            posts.append(
                NormalizedPost(
                    id=post_id,
                    platform=platform,
                    source_type="topic",
                    source_name=topic_from_sheet or "sheet_reload",
                    post_url=url or None,
                    text=text or None,
                    created_at=_parse_dt(created_raw),
                    scraped_at=scraped,
                    topic_query=topic_from_sheet,
                ),
            )
        return enrich_posts_reloaded_from_sheet(
            posts,
            platform=platform,
            topic_queries_key=topic_queries_key,
            profiles_key=profiles_key,
        )

    def _append_rows(self, sheet_name: str, rows: list[list[Any]]) -> None:
        if not rows:
            logger.info("No rows to append for sheet %s", sheet_name)
            return
        range_name = f"{sheet_name}!A:A"
        body = {"values": rows}
        self._execute(
            self._service.spreadsheets()
            .values()
            .append(
                spreadsheetId=self._spreadsheet_id,
                range=range_name,
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body=body,
            ),
        )
        logger.info("Appended %d rows to sheet %s", len(rows), sheet_name)

    @retry(
        retry=retry_if_exception(_is_retryable_http_error),
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=2, min=2, max=60),
        reraise=True,
    )
    def _execute(self, request: Any) -> dict[str, Any]:
        return request.execute()


def _selected_post_row(post: NormalizedPost) -> list[Any]:
    return [
        post.text or "",
        post.post_url or "",
        _iso(post.created_at),
        _iso(post.scraped_at),
        post.topic_query or post.source_name or "",
    ]


def _iso(value: datetime | None) -> str:
    if value is None:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
