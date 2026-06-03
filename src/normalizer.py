"""Normalize Apify raw items into unified NormalizedPost models."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from src.models import NormalizedPost, RawPost
from src.utils import first_present, parse_datetime

logger = logging.getLogger(__name__)

TEXT_KEYS = (
    "text",
    "caption",
    "captionText",
    "content",
    "body",
    "postText",
    "description",
    "full_text",
    "tweetText",
)
URL_KEYS = (
    "url",
    "postUrl",
    "post_url",
    "threadUrl",
    "thread_url",
    "link",
    "permalink",
    "tweetUrl",
    "twitterUrl",
)
ID_KEYS = ("id", "postId", "post_id", "threadId", "code", "shortCode", "postCode")
USERNAME_KEYS = (
    "username",
    "authorUsername",
    "author_username",
    "userName",
    "ownerUsername",
)
DISPLAY_NAME_KEYS = (
    "displayName",
    "authorName",
    "author_name",
    "authorFullName",
    "fullName",
    "name",
)
LIKES_KEYS = (
    "likes",
    "likesCount",
    "likeCount",
    "favorite_count",
    "favourite_count",
)
REPLIES_KEYS = ("replies", "repliesCount", "replyCount", "replyCount")
COMMENTS_KEYS = ("commentsCount", "comments_count", "commentCount")
REPOSTS_KEYS = (
    "reposts",
    "repostsCount",
    "repostCount",
    "retweets",
    "retweet_count",
    "retweetCount",
)
QUOTES_KEYS = ("quotes", "quotesCount", "quoteCount", "quote_count", "quoteCount")
VIEWS_KEYS = ("views", "viewsCount", "viewCount", "impressions")
DATE_KEYS = (
    "timestamp",
    "createdAt",
    "created_at",
    "date",
    "publishedAt",
    "takenAt",
    "takenAtISO",
    "takenAtFormatted",
    "time",
    "created_at_formatted",
    "tweetCreatedAt",
)
HASHTAG_KEYS = ("hashtags", "tags", "hashTags")
MEDIA_KEYS = ("mediaUrls", "media_urls", "images", "media", "attachments")
LANG_KEYS = ("language", "lang", "locale")
AUTHOR_USERNAME_KEYS = ("userName", "username")


def normalize_raw_posts(
    raw_posts: list[RawPost],
    period_start: datetime,
    period_end: datetime,
) -> list[NormalizedPost]:
    """Convert raw posts, filter by reporting period, attach warnings in raw_json."""
    normalized: list[NormalizedPost] = []

    for raw in raw_posts:
        try:
            post = normalize_single(raw)
            if post.created_at:
                created = post.created_at
                if created.tzinfo is None:
                    created = created.replace(tzinfo=timezone.utc)
                if created < period_start or created > period_end:
                    continue
            normalized.append(post)
        except Exception as exc:
            logger.exception(
                "Failed to normalize post from %s/%s: %s",
                raw.platform,
                raw.source_name,
                exc,
            )
    return normalized


def normalize_single(raw: RawPost) -> NormalizedPost:
    """Map one RawPost to NormalizedPost with flexible field extraction."""
    item = raw.item
    warnings: list[str] = []

    text = _as_str(first_present(item, TEXT_KEYS))
    post_url = _as_str(first_present(item, URL_KEYS))
    post_id = _as_str(first_present(item, ID_KEYS)) or _fallback_id(item, raw)
    author_username = _as_str(first_present(item, USERNAME_KEYS))
    if not author_username and isinstance(item.get("author"), dict):
        author_username = _as_str(first_present(item["author"], AUTHOR_USERNAME_KEYS))
    author_display_name = _as_str(first_present(item, DISPLAY_NAME_KEYS))

    created_raw = first_present(item, DATE_KEYS)
    created_at = parse_datetime(created_raw)
    if created_raw and not created_at:
        warnings.append("created_at_parse_failed")
        logger.warning(
            "Could not parse created_at for post %s | raw=%s",
            post_id,
            created_raw,
        )
    elif not created_raw:
        warnings.append("created_at_missing")
        logger.warning("Missing created_at for post %s", post_id)

    likes = _as_int(first_present(item, LIKES_KEYS))
    replies = _as_int(first_present(item, REPLIES_KEYS))
    comments = _as_int(first_present(item, COMMENTS_KEYS))
    reposts = _as_int(first_present(item, REPOSTS_KEYS))
    quotes = _as_int(first_present(item, QUOTES_KEYS))
    views = _as_int(first_present(item, VIEWS_KEYS))

    hashtags = _extract_hashtags(item)
    media_urls = _extract_media_urls(item)
    language = _as_str(first_present(item, LANG_KEYS))
    if not language:
        language = _as_str(item.get("lang"))

    raw_json = dict(item)
    if warnings:
        raw_json["_normalization_warnings"] = warnings

    return NormalizedPost(
        id=post_id,
        platform=raw.platform,
        source_type=raw.source_type,
        source_name=raw.source_name,
        author_username=author_username,
        author_display_name=author_display_name,
        post_url=post_url,
        text=text,
        created_at=created_at,
        scraped_at=raw.scraped_at,
        likes_count=likes,
        replies_count=replies,
        comments_count=comments,
        reposts_count=reposts,
        quotes_count=quotes,
        views_count=views,
        hashtags=hashtags,
        media_urls=media_urls,
        topic_query=raw.topic_query,
        language=language,
        raw_json=raw_json,
    )


def filter_by_period(
    posts: list[NormalizedPost],
    period_start: datetime,
    period_end: datetime,
) -> list[NormalizedPost]:
    """Keep posts inside [period_start, period_end]; posts without date are kept."""
    result: list[NormalizedPost] = []
    for post in posts:
        if post.created_at is None:
            result.append(post)
            continue
        created = post.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        if period_start <= created <= period_end:
            result.append(post)
    return result


def _fallback_id(item: dict[str, Any], raw: RawPost) -> str:
    url = first_present(item, URL_KEYS)
    if url:
        return str(url)
    text = first_present(item, TEXT_KEYS) or ""
    return f"{raw.platform}_{raw.source_type}_{hash(text) & 0xFFFFFFFF:08x}"


def _as_str(value: Any) -> str | None:
    if value is None:
        return None
    return str(value).strip() or None


def _as_int(value: Any) -> int:
    if value is None:
        return 0
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def _extract_hashtags(item: dict[str, Any]) -> list[str]:
    raw = first_present(item, HASHTAG_KEYS)
    if isinstance(raw, list):
        return [str(tag).lstrip("#") for tag in raw if tag]
    if isinstance(raw, str):
        return [part.lstrip("#") for part in raw.split() if part.startswith("#")]
    return []


def _extract_media_urls(item: dict[str, Any]) -> list[str]:
    raw = first_present(item, MEDIA_KEYS)
    urls: list[str] = []
    if isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, str):
                urls.append(entry)
            elif isinstance(entry, dict):
                url = first_present(entry, ("url", "src", "mediaUrl", "media_url"))
                if url:
                    urls.append(str(url))
    return urls
