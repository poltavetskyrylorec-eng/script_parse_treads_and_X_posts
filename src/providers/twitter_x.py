"""Twitter/X search Apify provider (UKR + EN channels)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from src.apify_runner import ApifyRunner
from src.models import RawPost
from src.settings import Settings
from src.utils import (
    build_twitter_x_handles_run_inputs,
    build_twitter_x_run_inputs,
    load_actor_inputs_config,
    resolve_twitter_handles,
)

logger = logging.getLogger(__name__)

# Tweet Scraper V2 — apidojo/tweet-scraper
APIFY_TWEET_SCRAPER_V2_ACTOR_ID = "61RPP7dywgiy0JPD0"


def _fetch_twitter_x_search(
    settings: Settings,
    runner: ApifyRunner,
    *,
    sources_key: str,
    content_language: str,
    channel_label: str,
) -> list[RawPost]:
    actor_config = load_actor_inputs_config().get("twitter_x", {})
    if not settings.apify_twitter_actor_id:
        if actor_config.get("enabled_if_env_exists"):
            logger.warning(
                "APIFY_TWITTER_ACTOR_ID is not set — skipping %s search",
                channel_label,
            )
        return []

    actor_id_env, run_inputs = build_twitter_x_run_inputs(
        max_posts_per_query=settings.x_max_posts_per_query,
        days_back=settings.x_days_back,
        content_language=content_language,
        sources_key=sources_key,
        timezone_name=settings.report_timezone,
    )
    try:
        actor_id = settings.resolve_actor_id(actor_id_env)
    except ValueError:
        logger.warning("Twitter/X actor id missing — skipping %s", channel_label)
        return []

    if not run_inputs:
        logger.warning("No %s queries — skipping %s search", sources_key, channel_label)
        return []

    run_input = run_inputs[0]
    terms = run_input.get("searchTerms", [])
    logger.info(
        "Fetching %s search | terms=%d lang=%s maxItems=%s",
        channel_label,
        len(terms),
        run_input.get("tweetLanguage"),
        run_input.get("maxItems"),
    )

    scraped_at = datetime.now(timezone.utc)
    raw_posts: list[RawPost] = []
    items = runner.run_actor(actor_id, run_input)
    for item in items:
        topic_query = _resolve_topic_query(item)
        raw_posts.append(
            RawPost(
                platform="twitter_x",
                source_type="topic",
                source_name=topic_query or "twitter_search",
                topic_query=topic_query,
                item=item,
                scraped_at=scraped_at,
            ),
        )
    return raw_posts


def _fetch_twitter_x_profiles(
    settings: Settings,
    runner: ApifyRunner,
    *,
    profiles_key: str,
    content_language: str,
    channel_label: str,
) -> list[RawPost]:
    if not settings.apify_twitter_actor_id:
        return []

    actor_id_env, run_inputs = build_twitter_x_handles_run_inputs(
        max_posts_per_handle=settings.x_max_posts_per_query,
        days_back=settings.x_days_back,
        content_language=content_language,
        profiles_key=profiles_key,
        timezone_name=settings.report_timezone,
    )
    try:
        actor_id = settings.resolve_actor_id(actor_id_env)
    except ValueError:
        return []

    if not run_inputs:
        return []

    run_input = run_inputs[0]
    handles = run_input.get("twitterHandles", [])
    if not handles:
        logger.warning("No handles for %s profiles — skip", channel_label)
        return []

    logger.info(
        "Fetching %s profiles | handles=%d maxItems=%s",
        channel_label,
        len(handles),
        run_input.get("maxItems"),
    )

    scraped_at = datetime.now(timezone.utc)
    raw_posts: list[RawPost] = []
    items = runner.run_actor(actor_id, run_input)
    for item in items:
        handle = _resolve_author_handle(item)
        raw_posts.append(
            RawPost(
                platform="twitter_x",
                source_type="profile",
                source_name=f"@{handle}" if handle else "twitter_profile",
                topic_query=None,
                item=item,
                scraped_at=scraped_at,
            ),
        )
    return raw_posts


def _fetch_twitter_x_channel(
    settings: Settings,
    runner: ApifyRunner,
    *,
    sources_key: str,
    content_language: str,
    channel_label: str,
    profiles_key: str | None = None,
) -> list[RawPost]:
    posts = _fetch_twitter_x_search(
        settings,
        runner,
        sources_key=sources_key,
        content_language=content_language,
        channel_label=channel_label,
    )
    if profiles_key:
        profile_posts = _fetch_twitter_x_profiles(
            settings,
            runner,
            profiles_key=profiles_key,
            content_language=content_language,
            channel_label=f"{channel_label} profiles",
        )
        posts = posts + profile_posts
    logger.info("%s total raw items: %d", channel_label, len(posts))
    return posts


def fetch_twitter_x_ukr(settings: Settings, runner: ApifyRunner) -> list[RawPost]:
    """
    Run Tweet Scraper V2 once for all twitter_x_ukr search terms.

    Actor: 61RPP7dywgiy0JPD0 (APIFY_TWITTER_ACTOR_ID).
    https://apify.com/apidojo/tweet-scraper
    """
    return _fetch_twitter_x_channel(
        settings,
        runner,
        sources_key="twitter_x_ukr",
        content_language=settings.x_content_language,
        channel_label="Twitter/X UKR",
    )


def fetch_twitter_x_en(settings: Settings, runner: ApifyRunner) -> list[RawPost]:
    """English X: 3 search terms + 5 profile handles, tweetLanguage en."""
    return _fetch_twitter_x_channel(
        settings,
        runner,
        sources_key="twitter_x_en",
        content_language="en",
        channel_label="Twitter/X EN",
        profiles_key="twitter_x_profiles_en",
    )


def fetch_twitter_x(settings: Settings, runner: ApifyRunner) -> list[RawPost]:
    """Alias for backward compatibility."""
    return fetch_twitter_x_ukr(settings, runner)


def _resolve_topic_query(item: dict) -> str | None:
    """Topic from apidojo includeSearchTerms (strips -filter:replies suffix)."""
    for key in ("searchTerm", "searchTerms", "query", "searchQuery", "search_query"):
        value = item.get(key)
        if not value:
            continue
        text = str(value).strip()
        if " -filter:replies" in text:
            text = text.split(" -filter:replies")[0].strip()
        return text or None
    return None


def _resolve_author_handle(item: dict) -> str | None:
    """Author handle from apidojo tweet item."""
    author = item.get("author") or item.get("user") or {}
    if isinstance(author, dict):
        for key in ("userName", "username", "screen_name", "handle"):
            value = author.get(key)
            if value:
                return str(value).lstrip("@").lower()
    for key in ("userName", "username", "screen_name"):
        value = item.get(key)
        if value:
            return str(value).lstrip("@").lower()
    url = str(item.get("url") or item.get("twitterUrl") or "")
    handles = resolve_twitter_handles([url])
    return handles[0] if handles else None
