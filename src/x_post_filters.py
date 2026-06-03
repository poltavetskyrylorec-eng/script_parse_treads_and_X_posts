"""Post-fetch filters for Ukrainian X (Twitter) channel."""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING

from src.models import NormalizedPost

if TYPE_CHECKING:
    from src.settings import Settings

logger = logging.getLogger(__name__)

_CYRILLIC_RE = re.compile(r"[\u0400-\u04FF]")
_REPLY_FLAG_KEYS = (
    "isReply",
    "is_reply",
    "inReplyToStatusId",
    "in_reply_to_status_id",
    "inReplyToUserId",
    "in_reply_to_user_id",
)
_UA_LANG_CODES = frozenset({"uk", "ukr", "ukrainian"})


def is_original_tweet(post: NormalizedPost) -> bool:
    """Exclude replies; keep originals, quotes, self-threads unless marked reply."""
    raw = post.raw_json or {}
    for key in _REPLY_FLAG_KEYS:
        value = raw.get(key)
        if key.startswith("is") and value is True:
            return False
        if key.startswith("in") and value not in (None, "", 0, False):
            return False
    return True


def is_ukrainian_tweet(post: NormalizedPost, *, min_cyrillic_ratio: float = 0.12) -> bool:
    """UA via language metadata or Cyrillic share in text."""
    lang = (post.language or "").strip().lower()
    if lang in _UA_LANG_CODES:
        return True
    text = (post.text or "").strip()
    if not text:
        return False
    cyrillic = len(_CYRILLIC_RE.findall(text))
    if cyrillic == 0:
        return False
    return (cyrillic / len(text)) >= min_cyrillic_ratio


def passes_engagement_threshold(
    post: NormalizedPost,
    *,
    min_likes: int,
    min_reposts: int,
) -> bool:
    """At least min_likes OR min_reposts (reposts/retweets)."""
    likes = post.likes_count or 0
    reposts = post.reposts_count or 0
    return likes >= min_likes or reposts >= min_reposts


def filter_x_ukr_posts(
    posts: list[NormalizedPost],
    settings: Settings,
) -> list[NormalizedPost]:
    """Apply UA X editorial filters after normalize/score."""
    kept: list[NormalizedPost] = []
    stats = {
        "in": len(posts),
        "reply": 0,
        "language": 0,
        "engagement": 0,
        "out": 0,
    }

    for post in posts:
        if not is_original_tweet(post):
            stats["reply"] += 1
            continue
        if not is_ukrainian_tweet(post):
            stats["language"] += 1
            continue
        if not passes_engagement_threshold(
            post,
            min_likes=settings.x_min_likes,
            min_reposts=settings.x_min_reposts,
        ):
            stats["engagement"] += 1
            continue
        kept.append(post)

    stats["out"] = len(kept)
    logger.info(
        "X UKR filters | in=%d out=%d | dropped: replies=%d lang=%d engagement=%d",
        stats["in"],
        stats["out"],
        stats["reply"],
        stats["language"],
        stats["engagement"],
    )
    return kept


def filter_x_en_posts(
    posts: list[NormalizedPost],
    settings: Settings,
) -> list[NormalizedPost]:
    """EN X: originals + engagement only (language via Apify tweetLanguage: en)."""
    kept: list[NormalizedPost] = []
    stats = {
        "in": len(posts),
        "reply": 0,
        "engagement": 0,
        "out": 0,
    }

    for post in posts:
        if not is_original_tweet(post):
            stats["reply"] += 1
            continue
        if not passes_engagement_threshold(
            post,
            min_likes=settings.x_min_likes,
            min_reposts=settings.x_min_reposts,
        ):
            stats["engagement"] += 1
            continue
        kept.append(post)

    stats["out"] = len(kept)
    logger.info(
        "X EN filters | in=%d out=%d | dropped: replies=%d engagement=%d",
        stats["in"],
        stats["out"],
        stats["reply"],
        stats["engagement"],
    )
    return kept
