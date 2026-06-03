"""Application settings loaded from environment variables."""

from __future__ import annotations

import base64
import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"


class Settings(BaseSettings):
    """Validated runtime configuration."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    apify_token: str = Field(alias="APIFY_TOKEN")
    apify_threads_profiles_actor_id: str = Field(
        alias="APIFY_THREADS_PROFILES_ACTOR_ID",
    )
    apify_threads_topics_actor_id: str = Field(
        alias="APIFY_THREADS_TOPICS_ACTOR_ID",
    )
    apify_twitter_actor_id: str | None = Field(
        default=None,
        alias="APIFY_TWITTER_ACTOR_ID",
    )
    claude_code_oauth_token: str = Field(alias="CLAUDE_CODE_OAUTH_TOKEN")
    claude_model: str = Field(default="claude-sonnet-4-6", alias="CLAUDE_MODEL")
    google_sheets_spreadsheet_id: str = Field(alias="GOOGLE_SHEETS_SPREADSHEET_ID")
    google_service_account_json_base64: str = Field(
        alias="GOOGLE_SERVICE_ACCOUNT_JSON_BASE64",
    )

    max_posts_per_source: int = Field(default=100, alias="MAX_POSTS_PER_SOURCE")
    top_posts_per_topic: int = Field(default=10, alias="TOP_POSTS_PER_TOPIC")
    x_top_posts_per_topic: int = Field(default=6, alias="X_TOP_POSTS_PER_TOPIC")
    x_max_posts_per_query: int = Field(default=40, alias="X_MAX_POSTS_PER_QUERY")
    x_days_back: int = Field(default=30, alias="TWITTER_X_DAYS_BACK")
    x_min_likes: int = Field(default=10, alias="X_MIN_LIKES")
    x_min_reposts: int = Field(default=3, alias="X_MIN_REPOSTS")
    x_content_language: str = Field(default="uk", alias="X_CONTENT_LANGUAGE")
    max_profile_posts_for_analysis: int = Field(
        default=80,
        alias="MAX_PROFILE_POSTS_FOR_ANALYSIS",
    )
    days_back: int = Field(default=7, alias="DAYS_BACK")
    report_timezone: str = Field(default="Europe/Kyiv", alias="REPORT_TIMEZONE")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    google_sheet_threads_ukr_selected_posts: str = Field(
        default="selected_posts_threads_ukr",
        alias="GOOGLE_SHEET_THREADS_UKR_SELECTED_POSTS",
    )
    google_sheet_threads_ukr_weekly_summary: str = Field(
        default="weekly_summary_threads_ukr",
        alias="GOOGLE_SHEET_THREADS_UKR_WEEKLY_SUMMARY",
    )
    google_sheet_x_ukr_selected_posts: str = Field(
        default="selected_posts_x_ukr",
        alias="GOOGLE_SHEET_X_UKR_SELECTED_POSTS",
    )
    google_sheet_x_ukr_weekly_summary: str = Field(
        default="weekly_summary_x_ukr",
        alias="GOOGLE_SHEET_X_UKR_WEEKLY_SUMMARY",
    )
    google_sheet_threads_en_selected_posts: str = Field(
        default="selected_posts_threads_en",
        alias="GOOGLE_SHEET_THREADS_EN_SELECTED_POSTS",
    )
    google_sheet_threads_en_weekly_summary: str = Field(
        default="weekly_summary_threads_en",
        alias="GOOGLE_SHEET_THREADS_EN_WEEKLY_SUMMARY",
    )
    google_sheet_x_en_selected_posts: str = Field(
        default="selected_posts_x_en",
        alias="GOOGLE_SHEET_X_EN_SELECTED_POSTS",
    )
    google_sheet_x_en_weekly_summary: str = Field(
        default="weekly_summary_x_en",
        alias="GOOGLE_SHEET_X_EN_WEEKLY_SUMMARY",
    )
    enable_threads_en: bool = Field(default=False, alias="ENABLE_THREADS_EN")
    enable_x_en: bool = Field(default=False, alias="ENABLE_X_EN")
    dry_run: bool = Field(default=False, alias="DRY_RUN")

    @field_validator("enable_threads_en", "enable_x_en", "dry_run", mode="before")
    @classmethod
    def parse_bool_flags(cls, value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if value is None:
            return False
        return str(value).strip().lower() in {"1", "true", "yes", "on"}

    @field_validator("apify_twitter_actor_id", mode="before")
    @classmethod
    def empty_twitter_id_to_none(cls, value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        return text or None

    def get_service_account_info(self) -> dict[str, Any]:
        """Decode base64 service account JSON without writing to disk."""
        try:
            raw = base64.b64decode(self.google_service_account_json_base64)
            return json.loads(raw.decode("utf-8"))
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(
                "GOOGLE_SERVICE_ACCOUNT_JSON_BASE64 must be valid base64 JSON",
            ) from exc

    def resolve_actor_id(self, env_key: str) -> str:
        """Resolve actor ID from settings attribute or os.environ."""
        mapping = {
            "APIFY_THREADS_PROFILES_ACTOR_ID": self.apify_threads_profiles_actor_id,
            "APIFY_THREADS_TOPICS_ACTOR_ID": self.apify_threads_topics_actor_id,
            "APIFY_TWITTER_ACTOR_ID": self.apify_twitter_actor_id,
        }
        actor_id = mapping.get(env_key) or os.environ.get(env_key, "").strip()
        if not actor_id:
            raise ValueError(f"Missing actor id for env key: {env_key}")
        return actor_id


@lru_cache
def get_settings() -> Settings:
    """Load settings once (with .env support for local runs)."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    return Settings()  # type: ignore[call-arg]
