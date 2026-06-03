"""Analysis channels (Threads/X × UKR/EN) and Google Sheet targets."""

from __future__ import annotations

from dataclasses import dataclass

from src.settings import Settings


@dataclass(frozen=True)
class SheetPair:
    """Selected posts + weekly summary sheet names for one channel."""

    selected_posts: str
    weekly_summary: str


@dataclass(frozen=True)
class AnalysisChannel:
    """One weekly analysis pipeline (Apify → Sheets → Claude)."""

    channel_id: str
    label: str
    enabled: bool
    sheets: SheetPair
    platform: str  # threads | twitter_x
    sources_queries_key: str
    sources_profiles_key: str
    has_profile_source: bool

    @property
    def claude_stages_label(self) -> str:
        """Human-readable Claude pipeline for logs and CLI report."""
        return "1-stage (weekly_x_analysis)" if self.platform == "twitter_x" else "3-stage"


def threads_ukr_channel(settings: Settings) -> AnalysisChannel:
    return AnalysisChannel(
        channel_id="threads_ukr",
        label="Український Threads",
        enabled=True,
        sheets=SheetPair(
            selected_posts=settings.google_sheet_threads_ukr_selected_posts,
            weekly_summary=settings.google_sheet_threads_ukr_weekly_summary,
        ),
        platform="threads",
        sources_queries_key="threads_topics",
        sources_profiles_key="threads_profiles",
        has_profile_source=True,
    )


def x_ukr_channel(settings: Settings) -> AnalysisChannel:
    return AnalysisChannel(
        channel_id="x_ukr",
        label="Український X (Twitter)",
        enabled=bool(settings.apify_twitter_actor_id),
        sheets=SheetPair(
            selected_posts=settings.google_sheet_x_ukr_selected_posts,
            weekly_summary=settings.google_sheet_x_ukr_weekly_summary,
        ),
        platform="twitter_x",
        sources_queries_key="twitter_x_ukr",
        sources_profiles_key="threads_profiles",
        has_profile_source=False,
    )


def threads_en_channel(settings: Settings) -> AnalysisChannel:
    """English Threads (US market); звіт Claude — українською."""
    return AnalysisChannel(
        channel_id="threads_en",
        label="English Threads (US)",
        enabled=settings.enable_threads_en,
        sheets=SheetPair(
            selected_posts=settings.google_sheet_threads_en_selected_posts,
            weekly_summary=settings.google_sheet_threads_en_weekly_summary,
        ),
        platform="threads",
        sources_queries_key="threads_topics_en",
        sources_profiles_key="threads_profiles_en",
        has_profile_source=True,
    )


def x_en_channel(settings: Settings) -> AnalysisChannel:
    """English X (US); звіт Claude — українською."""
    return AnalysisChannel(
        channel_id="x_en",
        label="English X (US)",
        enabled=settings.enable_x_en and bool(settings.apify_twitter_actor_id),
        sheets=SheetPair(
            selected_posts=settings.google_sheet_x_en_selected_posts,
            weekly_summary=settings.google_sheet_x_en_weekly_summary,
        ),
        platform="twitter_x",
        sources_queries_key="twitter_x_en",
        sources_profiles_key="twitter_x_profiles_en",
        has_profile_source=True,
    )


def all_channels(settings: Settings) -> list[AnalysisChannel]:
    return [
        threads_ukr_channel(settings),
        x_ukr_channel(settings),
        threads_en_channel(settings),
        x_en_channel(settings),
    ]


def active_channels(settings: Settings) -> list[AnalysisChannel]:
    return [ch for ch in all_channels(settings) if ch.enabled]
