"""Select posts for Claude analysis (top per topic, profiles slice)."""

from __future__ import annotations

import re

from src.models import NormalizedPost
from src.settings import Settings
from src.utils import load_sources_config

_PROFILE_USER_RE = re.compile(
    r"(?:threads\.com|x\.com|twitter\.com)/@?([^/?#]+)",
    re.IGNORECASE,
)

_APIFY_QUERY_SUFFIX_RE = re.compile(r"\s+-filter:replies\s*$", re.IGNORECASE)


def normalize_topic_query_key(
    raw_key: str | None,
    configured_queries: list[str],
) -> str | None:
    """
    Map Apify/search topic string to a key from sources.yaml.

    Handles suffixes like `` -filter:replies`` and fuzzy token overlap.
    """
    if not configured_queries:
        return raw_key
    if not raw_key or not str(raw_key).strip():
        return configured_queries[0]

    cleaned = _APIFY_QUERY_SUFFIX_RE.sub("", str(raw_key).strip())
    if cleaned in configured_queries:
        return cleaned

    lower_cleaned = cleaned.lower()
    for query in configured_queries:
        q = str(query)
        if q.lower() == lower_cleaned:
            return q
        if q.lower() in lower_cleaned or lower_cleaned in q.lower():
            return q

    best_query = configured_queries[0]
    best_score = 0
    for query in configured_queries:
        tokens = [t for t in query.lower().split() if len(t) > 2]
        if not tokens:
            continue
        score = sum(1 for token in tokens if token in lower_cleaned)
        if query.lower() in lower_cleaned:
            score += 3
        if score > best_score:
            best_score = score
            best_query = query
    return best_query if best_score > 0 else cleaned


def split_posts_for_analysis(
    posts: list[NormalizedPost],
) -> tuple[list[NormalizedPost], list[NormalizedPost]]:
    """Split deduped scored posts into profile and topic lists."""
    profiles = [p for p in posts if p.source_type == "profile"]
    topics = [p for p in posts if p.source_type == "topic"]
    return profiles, topics


def top_posts_per_topic(
    topic_posts: list[NormalizedPost],
    per_topic: int,
    configured_queries: list[str] | None = None,
) -> dict[str, list[NormalizedPost]]:
    """
    Top N posts by popularity_score for each configured search query.

    One Apify run = one searchQuery; keys match config/sources.yaml order.
    """
    queries = [str(q) for q in (configured_queries or load_sources_config().get("threads_topics", []))]
    buckets: dict[str, list[NormalizedPost]] = {q: [] for q in queries}

    for post in topic_posts:
        raw_key = (post.topic_query or post.source_name or "").strip()
        key = normalize_topic_query_key(raw_key, queries) or raw_key
        if key not in buckets:
            buckets[key] = []
        buckets[key].append(post)

    result: dict[str, list[NormalizedPost]] = {}
    for query in queries:
        query_key = str(query)
        ranked = sorted(
            buckets.get(query_key, []),
            key=lambda p: p.popularity_score,
            reverse=True,
        )
        result[query_key] = ranked[:per_topic]
    return result


def select_profile_posts_for_analysis(
    profile_posts: list[NormalizedPost],
    max_posts: int,
) -> list[NormalizedPost]:
    """Posts from profiles for the reporting week (top by popularity if over cap)."""
    ranked = sorted(profile_posts, key=lambda p: p.popularity_score, reverse=True)
    return ranked[:max_posts]


def _profile_username_from_post(post: NormalizedPost) -> str | None:
    """Resolve @handle from post URL, author, or source_name."""
    if post.post_url:
        match = _PROFILE_USER_RE.search(post.post_url)
        if match:
            return match.group(1).lower()
    if post.author_username:
        return post.author_username.lstrip("@").lower()
    if post.source_name:
        name = post.source_name.strip()
        if name.startswith("@"):
            return name.lstrip("@").lower()
        match = _PROFILE_USER_RE.search(name)
        if match:
            return match.group(1).lower()
    return None


def select_profiles_for_channel(
    profile_posts: list[NormalizedPost],
    settings: Settings,
    *,
    channel_id: str,
    sources_profiles_key: str,
) -> list[NormalizedPost]:
    """
    Profile selection policy per channel.

    threads_en / x_en: top N per tracked account.
    threads_ukr: global cap across all profiles.
    """
    if channel_id in ("threads_en", "x_en"):
        per_profile = (
            settings.x_top_posts_per_topic
            if channel_id == "x_en"
            else settings.top_posts_per_topic
        )
        return top_posts_per_profile(
            profile_posts,
            per_profile,
            profiles_key=sources_profiles_key,
        )
    return select_profile_posts_for_analysis(
        profile_posts,
        settings.max_profile_posts_for_analysis,
    )


def top_posts_per_profile(
    profile_posts: list[NormalizedPost],
    per_profile: int,
    *,
    profiles_key: str = "threads_profiles",
) -> list[NormalizedPost]:
    """Top N posts by popularity for each tracked profile (config order)."""
    ordered_usernames: list[str] = []
    for url in load_sources_config().get(profiles_key, []):
        match = _PROFILE_USER_RE.search(str(url))
        if match:
            ordered_usernames.append(match.group(1).lower())

    buckets: dict[str, list[NormalizedPost]] = {u: [] for u in ordered_usernames}
    for post in profile_posts:
        username = _profile_username_from_post(post)
        if username and username in buckets:
            buckets[username].append(post)

    merged: list[NormalizedPost] = []
    for username in ordered_usernames:
        ranked = sorted(
            buckets.get(username, []),
            key=lambda p: p.popularity_score,
            reverse=True,
        )
        merged.extend(ranked[:per_profile])
    return merged


def collect_selected_posts_for_sheet(
    topics_by_query: dict[str, list[NormalizedPost]],
    profile_posts: list[NormalizedPost],
) -> list[NormalizedPost]:
    """Union of top-per-topic + profile posts for the selected-posts sheet (dedup by id)."""
    seen: set[str] = set()
    merged: list[NormalizedPost] = []
    for posts in topics_by_query.values():
        for post in posts:
            if post.id in seen:
                continue
            seen.add(post.id)
            merged.append(post)
    for post in profile_posts:
        if post.id in seen:
            continue
        seen.add(post.id)
        merged.append(post)
    return sorted(merged, key=lambda p: p.popularity_score, reverse=True)


def tracked_profile_usernames(
    profiles_key: str = "threads_profiles",
) -> set[str]:
    """Usernames from config/sources.yaml profile URL list."""
    names: set[str] = set()
    for url in load_sources_config().get(profiles_key, []):
        match = _PROFILE_USER_RE.search(str(url))
        if match:
            names.add(match.group(1).lower())
    return names


def guess_x_topic_query(text: str | None, queries: list[str]) -> str | None:
    """Match reloaded X post text to configured search query (best effort)."""
    if not queries:
        return None
    if not text or not text.strip():
        return queries[0]
    lower = text.lower()
    best_query = queries[0]
    best_score = 0
    for query in queries:
        tokens = [t for t in query.lower().split() if len(t) > 2]
        if not tokens:
            continue
        score = sum(1 for token in tokens if token in lower)
        if query.lower() in lower:
            score += 3
        if score > best_score:
            best_score = score
            best_query = query
    return best_query if best_score > 0 else queries[0]


def enrich_posts_reloaded_from_sheet(
    posts: list[NormalizedPost],
    *,
    platform: str = "threads",
    topic_queries_key: str = "threads_topics",
    profiles_key: str = "threads_profiles",
) -> list[NormalizedPost]:
    """Restore source_type/topic_query after 4-column sheet export."""
    sources = load_sources_config()
    configured_topics = [str(q) for q in sources.get(topic_queries_key, [])]
    profiles = (
        tracked_profile_usernames(profiles_key)
        if platform in ("threads", "twitter_x")
        else set()
    )
    enriched: list[NormalizedPost] = []
    for post in posts:
        url = (post.post_url or "").lower()
        username_match = _PROFILE_USER_RE.search(url)
        username = username_match.group(1).lower() if username_match else ""
        if platform in ("threads", "twitter_x") and username in profiles:
            enriched.append(
                post.model_copy(
                    update={
                        "source_type": "profile",
                        "source_name": f"@{username}",
                        "topic_query": None,
                    },
                ),
            )
            continue
        topic_query = post.topic_query
        if not topic_query and post.source_name in configured_topics:
            topic_query = post.source_name
        if not topic_query and platform == "twitter_x":
            topic_query = guess_x_topic_query(post.text, configured_topics)
        topic_query = normalize_topic_query_key(topic_query, configured_topics)
        enriched.append(
            post.model_copy(
                update={
                    "source_type": "topic",
                    "topic_query": topic_query,
                },
            ),
        )
    return enriched
