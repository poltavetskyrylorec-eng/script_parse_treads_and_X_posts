"""Threads topics/search Apify provider."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from src.apify_runner import ApifyRunner
from src.models import RawPost
from src.settings import Settings
from src.utils import build_threads_topic_run_inputs

logger = logging.getLogger(__name__)


def fetch_threads_topics(
    settings: Settings,
    runner: ApifyRunner,
    *,
    topics_key: str = "threads_topics",
    channel_label: str = "Threads topics",
) -> list[RawPost]:
    """
    Run Threads topics actor once per searchQuery.

    Actor FP43CZrdHtiSNn4SY accepts a single searchQuery per run.
    """
    actor_id_env, run_inputs = build_threads_topic_run_inputs(
        settings.max_posts_per_source,
        topics_key=topics_key,
        timezone_name=settings.report_timezone,
    )
    actor_id = settings.resolve_actor_id(actor_id_env)

    if not run_inputs:
        logger.warning("No topic queries configured — skipping Threads topics")
        return []

    logger.info(
        "Fetching %s | queries=%d timezone=%s",
        channel_label,
        len(run_inputs),
        settings.report_timezone,
    )

    scraped_at = datetime.now(timezone.utc)
    raw_posts: list[RawPost] = []

    for run_input in run_inputs:
        query = run_input.get("searchQuery", "")
        logger.info(
            "Topics actor run | searchQuery=%r before=%s after=%s maxPosts=%s sort=%s",
            query,
            run_input.get("before"),
            run_input.get("after"),
            run_input.get("maxPosts"),
            run_input.get("sort"),
        )
        items = runner.run_actor(actor_id, run_input)
        for item in items:
            topic_query = _resolve_topic_query(item, query)
            raw_posts.append(
                RawPost(
                    platform="threads",
                    source_type="topic",
                    source_name=topic_query or "topic_search",
                    topic_query=topic_query,
                    item=item,
                    scraped_at=scraped_at,
                ),
            )

    return raw_posts


def _resolve_topic_query(item: dict, fallback_query: str) -> str | None:
    for key in ("searchQuery", "query", "search_query", "topic", "keyword"):
        if item.get(key):
            return str(item[key])
    return fallback_query or None
