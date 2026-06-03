"""Deduplicate normalized posts by URL, id, or content hash."""

from __future__ import annotations

import logging

from src.models import NormalizedPost
from src.utils import content_hash, normalize_text_for_hash

logger = logging.getLogger(__name__)


def deduplicate_posts(posts: list[NormalizedPost]) -> list[NormalizedPost]:
    """
    Remove duplicates using priority:
    1) post_url
    2) id
    3) hash(platform + author + text[:300])
    """
    seen_urls: set[str] = set()
    seen_ids: set[str] = set()
    seen_hashes: set[str] = set()
    result: list[NormalizedPost] = []
    removed = 0

    for post in posts:
        if post.post_url:
            key = post.post_url.strip().lower()
            if key in seen_urls:
                removed += 1
                continue
            seen_urls.add(key)

        if post.id:
            id_key = f"{post.platform}:{post.id}"
            if id_key in seen_ids:
                removed += 1
                continue
            seen_ids.add(id_key)

        hash_key = content_hash(
            post.platform,
            post.author_username,
            post.text,
        )
        if hash_key in seen_hashes:
            removed += 1
            continue
        seen_hashes.add(hash_key)
        result.append(post)

    if removed:
        logger.info("Deduplication removed %d duplicate posts", removed)
    return result
