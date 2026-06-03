"""Threads profiles Apify provider."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from src.apify_runner import ApifyRunner
from src.models import RawPost
from src.settings import Settings
from src.utils import build_threads_profiles_input, extract_username_from_profile_url

logger = logging.getLogger(__name__)


def fetch_threads_profiles(
    settings: Settings,
    runner: ApifyRunner,
    *,
    profiles_key: str = "threads_profiles",
    channel_label: str = "Threads profiles",
) -> list[RawPost]:
    """Run Threads profiles actor (usernames + maxPostsPerProfile)."""
    actor_id_env, run_input = build_threads_profiles_input(
        settings.max_posts_per_source,
        profiles_key=profiles_key,
    )
    actor_id = settings.resolve_actor_id(actor_id_env)
    usernames = run_input.get("usernames", [])
    logger.info(
        "Fetching %s | usernames=%d maxPostsPerProfile=%s",
        channel_label,
        len(usernames),
        run_input.get("maxPostsPerProfile"),
    )

    if not usernames:
        logger.warning("No usernames resolved for Threads profiles — skipping actor run")
        return []

    items = runner.run_actor(actor_id, run_input)
    scraped_at = datetime.now(timezone.utc)
    raw_posts: list[RawPost] = []

    for item in items:
        if not _is_post_item(item):
            continue
        source_name = _resolve_source_name(item, usernames)
        raw_posts.append(
            RawPost(
                platform="threads",
                source_type="profile",
                source_name=source_name,
                item=item,
                scraped_at=scraped_at,
            ),
        )
    return raw_posts


def _is_post_item(item: dict) -> bool:
    """Skip profile metadata rows from dataset (type=profile)."""
    if item.get("type") == "profile":
        return False
    return bool(item.get("postId") or item.get("postUrl") or item.get("text"))


def _resolve_source_name(item: dict, usernames: list[str]) -> str:
    for key in ("username", "authorUsername", "author_username", "userName"):
        if item.get(key):
            return f"@{item[key]}"
    for key in ("profileUrl", "profile_url", "authorUrl", "userUrl"):
        url = item.get(key)
        if url:
            username = extract_username_from_profile_url(str(url))
            if username:
                return f"@{username}"
            return str(url)
    if usernames:
        return f"@{usernames[0]}"
    return "unknown_profile"
