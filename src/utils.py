"""Shared utilities: safe dict access, YAML config, dates, actor input builders."""

from __future__ import annotations

import copy
import hashlib
import re
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import yaml

from src.settings import CONFIG_DIR, PROJECT_ROOT


def safe_get(data: dict[str, Any] | None, *keys: str, default: Any = None) -> Any:
    """Traverse nested dicts using multiple possible key names."""
    if not data:
        return default
    current: Any = data
    for key in keys:
        if not isinstance(current, dict):
            return default
        if key in current:
            current = current[key]
            continue
        return default
    return current if current is not None else default


def first_present(data: dict[str, Any], keys: tuple[str, ...], default: Any = None) -> Any:
    """Return first non-empty value for any of the given keys."""
    for key in keys:
        value = data.get(key)
        if value is not None and value != "":
            return value
    return default


def load_yaml(path: Path) -> dict[str, Any]:
    """Load YAML file as dict (UTF-8)."""
    with path.open(encoding="utf-8-sig") as handle:
        content = yaml.safe_load(handle)
    return content if isinstance(content, dict) else {}


def load_sources_config() -> dict[str, Any]:
    return load_yaml(CONFIG_DIR / "sources.yaml")


def load_actor_inputs_config() -> dict[str, Any]:
    return load_yaml(CONFIG_DIR / "actor_inputs.yaml")


def _provider_config(provider_key: str) -> dict[str, Any]:
    provider = load_actor_inputs_config().get(provider_key, {})
    if not provider:
        raise KeyError(f"Unknown provider key in actor_inputs.yaml: {provider_key}")
    return provider


def resolve_threads_usernames(profile_entries: list[str]) -> list[str]:
    """
    Convert Threads profile URLs or @handles to usernames for Apify actor.

    Actor expects: usernames: ["gorokhovsky"] (without @).
    """
    usernames: list[str] = []
    seen: set[str] = set()
    for entry in profile_entries:
        text = str(entry).strip()
        if not text:
            continue
        if "threads.com" in text.lower():
            username = extract_username_from_profile_url(text)
        else:
            username = text.lstrip("@")
        if username and username not in seen:
            seen.add(username)
            usernames.append(username)
    return usernames


def previous_calendar_week_dates(
    reference: datetime | None = None,
    timezone_name: str = "Europe/Kyiv",
) -> tuple[date, date]:
    """Локальні дати пн–нд попереднього календарного тижня."""
    tz = ZoneInfo(timezone_name)
    if reference is None:
        ref = datetime.now(tz)
    elif reference.tzinfo is None:
        ref = reference.replace(tzinfo=timezone.utc).astimezone(tz)
    else:
        ref = reference.astimezone(tz)

    today = ref.date()
    this_monday = today - timedelta(days=today.weekday())
    prev_monday = this_monday - timedelta(days=7)
    prev_sunday = prev_monday + timedelta(days=6)
    return prev_monday, prev_sunday


def previous_calendar_week_bounds(
    reference: datetime | None = None,
    timezone_name: str = "Europe/Kyiv",
) -> tuple[datetime, datetime]:
    """
    Попередній повний календарний тиждень (пн 00:00 — нд 23:59:59.999999).

    При щотижневому запуску в понеділок збирає пости за минулий тиждень,
    а не ковзне вікно «останні 7 днів від зараз».
    """
    tz = ZoneInfo(timezone_name)
    prev_monday, prev_sunday = previous_calendar_week_dates(reference, timezone_name)

    period_start = datetime(
        prev_monday.year,
        prev_monday.month,
        prev_monday.day,
        0,
        0,
        0,
        tzinfo=tz,
    )
    period_end = datetime(
        prev_sunday.year,
        prev_sunday.month,
        prev_sunday.day,
        23,
        59,
        59,
        999999,
        tzinfo=tz,
    )
    return (
        period_start.astimezone(timezone.utc),
        period_end.astimezone(timezone.utc),
    )


def apify_threads_topic_date_bounds(
    *,
    reference: datetime | None = None,
    timezone_name: str | None = None,
) -> tuple[str, str]:
    """
    Date bounds for topics actor FP43CZrdHtiSNn4SY (YYYY-MM-DD).

    Семантика полів actor (як у Apify date filters):
    - after: нижня межа (пости після цієї дати) → понеділок попереднього тижня
    - before: верхня межа (пости до цієї дати) → неділя попереднього тижня

    Returns:
        (after_date, before_date)
    """
    tz_name = timezone_name or os.environ.get("REPORT_TIMEZONE", "Europe/Kyiv")
    prev_monday, prev_sunday = previous_calendar_week_dates(reference, tz_name)
    return prev_monday.isoformat(), prev_sunday.isoformat()


def build_threads_profiles_input(
    max_posts_per_profile: int,
    *,
    profiles_key: str = "threads_profiles",
) -> tuple[str, dict[str, Any]]:
    """Build run input for TR76ZDuXcnEjKLM02 (Threads profiles actor)."""
    provider = _provider_config("threads_profiles")
    sources = load_sources_config()
    run_input = copy.deepcopy(provider.get("input", {}))

    profile_entries = sources.get(profiles_key, [])
    run_input["usernames"] = resolve_threads_usernames(profile_entries)
    run_input["maxPostsPerProfile"] = max_posts_per_profile

    return provider["actor_id_env"], run_input


def build_threads_topic_run_inputs(
    max_posts: int,
    *,
    topics_key: str = "threads_topics",
    timezone_name: str = "Europe/Kyiv",
    reference: datetime | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """
    Build one run input per search query for FP43CZrdHtiSNn4SY.

    Actor accepts a single searchQuery per run.
    """
    provider = _provider_config("threads_topics")
    sources = load_sources_config()
    template = copy.deepcopy(provider.get("input", {}))
    queries = sources.get(topics_key, [])
    after_date, before_date = apify_threads_topic_date_bounds(
        reference=reference,
        timezone_name=timezone_name,
    )

    run_inputs: list[dict[str, Any]] = []
    for query in queries:
        run_input = copy.deepcopy(template)
        run_input["searchQuery"] = str(query).strip()
        run_input["maxPosts"] = max_posts
        run_input["after"] = after_date
        run_input["before"] = before_date
        if "sort" in run_input and isinstance(run_input["sort"], str):
            run_input["sort"] = run_input["sort"].strip().lower()
        run_inputs.append(run_input)

    return provider["actor_id_env"], run_inputs


def rolling_period_bounds(
    days_back: int,
    *,
    reference: datetime | None = None,
    timezone_name: str = "Europe/Kyiv",
) -> tuple[datetime, datetime]:
    """Rolling window [now - days_back, now] in report timezone (for X UKR)."""
    tz = ZoneInfo(timezone_name)
    if reference is None:
        ref = datetime.now(tz)
    elif reference.tzinfo is None:
        ref = reference.replace(tzinfo=timezone.utc).astimezone(tz)
    else:
        ref = reference.astimezone(tz)

    period_end = ref
    start_date = (ref.date() - timedelta(days=max(days_back, 1)))
    period_start = datetime(
        start_date.year,
        start_date.month,
        start_date.day,
        0,
        0,
        0,
        tzinfo=tz,
    )
    return (
        period_start.astimezone(timezone.utc),
        period_end.astimezone(timezone.utc),
    )


def apify_twitter_date_bounds(
    days_back: int,
    *,
    reference: datetime | None = None,
    timezone_name: str = "Europe/Kyiv",
) -> tuple[str, str]:
    """YYYY-MM-DD for actor timeSince / timeUntil."""
    tz = ZoneInfo(timezone_name)
    if reference is None:
        ref = datetime.now(tz)
    elif reference.tzinfo is None:
        ref = reference.replace(tzinfo=timezone.utc).astimezone(tz)
    else:
        ref = reference.astimezone(tz)

    until_date = ref.date()
    since_date = until_date - timedelta(days=max(days_back, 1))
    return since_date.isoformat(), until_date.isoformat()


def build_twitter_x_run_inputs(
    *,
    max_posts_per_query: int,
    days_back: int = 30,
    content_language: str = "uk",
    sources_key: str = "twitter_x_ukr",
    timezone_name: str = "Europe/Kyiv",
) -> tuple[str, list[dict[str, Any]]]:
    """
    Build Apify input for Tweet Scraper V2 (apidojo, 61RPP7dywgiy0JPD0).

    Один run на всі теми; engagement/replies — у Python (x_post_filters).
    Повертає list з одним dict для сумісності з fetch_twitter_x_ukr.
    """
    provider = _provider_config("twitter_x")
    sources = load_sources_config()
    template = copy.deepcopy(provider.get("input", {}))
    queries = [str(q).strip() for q in sources.get(sources_key, []) if str(q).strip()]
    since_date, until_date = apify_twitter_date_bounds(
        days_back,
        timezone_name=timezone_name,
    )

    per_query_cap = max(20, max_posts_per_query)
    run_input = copy.deepcopy(template)
    run_input["searchTerms"] = [f"{q} -filter:replies" for q in queries]
    run_input["maxItems"] = per_query_cap * max(len(queries), 1)
    run_input["sort"] = run_input.get("sort") or "Top"
    run_input["tweetLanguage"] = (content_language or "uk").strip().lower() or "uk"
    run_input["includeSearchTerms"] = True
    run_input["start"] = since_date
    run_input["end"] = until_date
    run_input["startUrls"] = []
    run_input["twitterHandles"] = []

    return provider["actor_id_env"], [run_input]


_X_TWITTER_HANDLE_RE = re.compile(
    r"(?:https?://)?(?:www\.)?(?:x\.com|twitter\.com)/@?([^/?#]+)",
    re.IGNORECASE,
)


def resolve_twitter_handles(entries: list[str]) -> list[str]:
    """Extract handles from x.com/twitter.com URLs or @handle strings."""
    handles: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        text = str(entry).strip()
        if not text:
            continue
        match = _X_TWITTER_HANDLE_RE.search(text)
        handle = match.group(1) if match else text.lstrip("@").split("/")[0]
        handle = handle.lower()
        if handle and handle not in seen:
            seen.add(handle)
            handles.append(handle)
    return handles


def build_twitter_x_handles_run_inputs(
    *,
    max_posts_per_handle: int,
    days_back: int = 30,
    content_language: str = "en",
    profiles_key: str = "twitter_x_profiles_en",
    timezone_name: str = "Europe/Kyiv",
) -> tuple[str, list[dict[str, Any]]]:
    """Apify Tweet Scraper V2 — one run for twitterHandles (profile timeline)."""
    provider = _provider_config("twitter_x")
    sources = load_sources_config()
    template = copy.deepcopy(provider.get("input", {}))
    handles = resolve_twitter_handles(
        [str(h) for h in sources.get(profiles_key, [])],
    )
    since_date, until_date = apify_twitter_date_bounds(
        days_back,
        timezone_name=timezone_name,
    )

    per_handle_cap = max(20, max_posts_per_handle)
    run_input = copy.deepcopy(template)
    run_input["searchTerms"] = []
    run_input["twitterHandles"] = handles
    run_input["maxItems"] = per_handle_cap * max(len(handles), 1)
    run_input["sort"] = run_input.get("sort") or "Top"
    run_input["tweetLanguage"] = (content_language or "en").strip().lower() or "en"
    run_input["includeSearchTerms"] = False
    run_input["start"] = since_date
    run_input["end"] = until_date
    run_input["startUrls"] = []

    return provider["actor_id_env"], [run_input]


def period_bounds_for_platform(
    platform: str,
    *,
    days_back: int = 7,
    x_days_back: int = 30,
    reference: datetime | None = None,
    timezone_name: str = "Europe/Kyiv",
) -> tuple[datetime, datetime]:
    """Threads: previous calendar week; X: rolling N days."""
    if platform == "twitter_x":
        return rolling_period_bounds(
            x_days_back,
            reference=reference,
            timezone_name=timezone_name,
        )
    return period_bounds(
        days_back,
        reference=reference,
        timezone_name=timezone_name,
    )


def build_actor_input(
    provider_key: str,
    settings_max_items: int,
    days_back: int = 7,
) -> tuple[str, dict[str, Any]]:
    """
    Legacy/generic builder. Prefer build_threads_profiles_input /
    build_threads_topic_run_inputs for Threads actors.
    """
    if provider_key == "threads_profiles":
        return build_threads_profiles_input(settings_max_items)
    if provider_key == "threads_topics":
        actor_id_env, inputs = build_threads_topic_run_inputs(settings_max_items)
        if not inputs:
            return actor_id_env, {}
        return actor_id_env, inputs[0]

    actor_config = load_actor_inputs_config()
    sources = load_sources_config()
    provider = actor_config.get(provider_key, {})
    if not provider:
        raise KeyError(f"Unknown provider key in actor_inputs.yaml: {provider_key}")

    actor_id_env = provider["actor_id_env"]
    run_input = copy.deepcopy(provider.get("input", {}))

    if provider_key == "twitter_x":
        _, inputs = build_twitter_x_run_inputs(
            max_posts_per_query=max(20, settings_max_items),
            sources_key="twitter_x_ukr",
        )
        if not inputs:
            return actor_id_env, run_input
        return actor_id_env, inputs[0]

    if "maxItems" in run_input:
        run_input["maxItems"] = settings_max_items

    return actor_id_env, run_input


def parse_datetime(value: Any) -> datetime | None:
    """Parse ISO or common timestamp formats to UTC-aware datetime."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1e12:
            ts /= 1000.0
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    text = str(value).strip()
    if not text:
        return None
    if text.isdigit():
        return parse_datetime(int(text))
    text = text.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d",
        "%a %b %d %H:%M:%S %z %Y",  # Twitter: Thu May 28 15:03:00 +0000 2026
    ):
        try:
            parsed = datetime.strptime(text, fmt)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def period_bounds(
    days_back: int = 7,
    *,
    reference: datetime | None = None,
    timezone_name: str | None = None,
) -> tuple[datetime, datetime]:
    """
    Вікно звіту: попередній календарний тиждень (пн–нд).

    days_back залишено для сумісності з ENV; довжина вікна завжди 7 днів тижня.
    """
    _ = days_back
    tz_name = timezone_name or os.environ.get("REPORT_TIMEZONE", "Europe/Kyiv")
    return previous_calendar_week_bounds(reference, tz_name)


def period_date_labels(
    timezone_name: str = "Europe/Kyiv",
    reference: datetime | None = None,
) -> tuple[date, date]:
    """Локальні дати пн–нд попереднього тижня для логів і звітів."""
    return previous_calendar_week_dates(reference, timezone_name)


def normalize_text_for_hash(text: str | None, max_len: int = 300) -> str:
    if not text:
        return ""
    collapsed = re.sub(r"\s+", " ", text.strip().lower())
    return collapsed[:max_len]


def content_hash(platform: str, author: str | None, text: str | None) -> str:
    payload = f"{platform}|{author or ''}|{normalize_text_for_hash(text)}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def extract_username_from_profile_url(url: str) -> str | None:
    match = re.search(r"threads\.com/@([^/?#]+)", url, re.IGNORECASE)
    return match.group(1) if match else None


def prompts_dir() -> Path:
    return PROJECT_ROOT / "prompts"
