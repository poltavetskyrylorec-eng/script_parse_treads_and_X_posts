"""Weekly trend analysis via Claude Code CLI (3-stage pipeline)."""

from __future__ import annotations

import json
import logging
import os
import subprocess
from datetime import datetime

from src.models import NormalizedPost, WeeklySummary
from src.settings import Settings
from src.summary_sections import parse_summary_sections
from src.theme_config import (
    x_profile_labels,
    x_profile_labels_display,
    x_theme_block_by_query,
    x_theme_blocks,
)
from src.utils import period_date_labels, prompts_dir, utc_now

logger = logging.getLogger(__name__)


X_WEEKLY_PROMPT = "weekly_x_analysis.md"
X_WEEKLY_PROMPT_EN = "weekly_x_analysis_en.md"

_X_WEEKLY_PROMPT_BY_CHANNEL: dict[str, str] = {
    "x_ukr": X_WEEKLY_PROMPT,
    "x_en": X_WEEKLY_PROMPT_EN,
}

THREADS_TOPICS_PROMPT = "weekly_topics_analysis.md"
THREADS_PROFILES_PROMPT = "weekly_profiles_analysis.md"
THREADS_FINAL_PROMPT = "weekly_final_synthesis.md"

THREADS_EN_TOPICS_PROMPT = "weekly_topics_analysis_en.md"
THREADS_EN_PROFILES_PROMPT = "weekly_profiles_analysis_en.md"
THREADS_EN_FINAL_PROMPT = "weekly_final_synthesis_en.md"

_THREADS_PROMPTS_BY_CHANNEL: dict[str, tuple[str, str, str]] = {
    "threads_ukr": (
        THREADS_TOPICS_PROMPT,
        THREADS_PROFILES_PROMPT,
        THREADS_FINAL_PROMPT,
    ),
    "threads_en": (
        THREADS_EN_TOPICS_PROMPT,
        THREADS_EN_PROFILES_PROMPT,
        THREADS_EN_FINAL_PROMPT,
    ),
}


class ClaudeAnalyzer:
    """
    Threads: 3 Claude calls (topics → profiles → final synthesis).
    X (Twitter): 1 call — weekly_x_analysis.md (topics only, 11 sections).
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def analyze_weekly(
        self,
        profile_posts: list[NormalizedPost],
        topics_by_query: dict[str, list[NormalizedPost]],
        period_start: datetime,
        period_end: datetime,
        *,
        total_posts_in_pipeline: int,
        channel_label: str = "Social trends",
        skip_profiles_stage: bool = False,
        platform: str = "threads",
        channel_id: str = "threads_ukr",
    ) -> WeeklySummary:
        """Run channel analysis; return final summary + intermediate texts."""
        if platform == "twitter_x":
            return self._analyze_weekly_x(
                topics_by_query,
                profile_posts,
                period_start,
                period_end,
                total_posts_in_pipeline=total_posts_in_pipeline,
                channel_label=channel_label,
                channel_id=channel_id,
            )

        run_at = utc_now()
        period_from, period_to = period_date_labels(self._settings.report_timezone)

        topics_analysis = ""
        profiles_analysis = ""
        final_summary = ""
        summary_sections: list[str] = []
        error_message: str | None = None
        success = True

        try:
            logger.info(
                "Claude stage 1/3: topics [%s] (%d themes)",
                channel_label,
                len(topics_by_query),
            )
            topics_analysis = self._analyze_topics(
                topics_by_query,
                period_start,
                period_end,
                period_from,
                period_to,
                channel_label=channel_label,
                channel_id=channel_id,
            )

            if skip_profiles_stage or not profile_posts:
                profiles_analysis = (
                    f"Канал «{channel_label}»: окремих профілів немає, "
                    "аналіз лише за пошуковими темами."
                )
                logger.info("Claude stage 2/3: profiles skipped (%s)", channel_label)
            else:
                logger.info(
                    "Claude stage 2/3: profiles analysis (%d posts)",
                    len(profile_posts),
                )
                profiles_analysis = self._analyze_profiles(
                    profile_posts,
                    period_start,
                    period_end,
                    period_from,
                    period_to,
                    channel_label=channel_label,
                    channel_id=channel_id,
                )

            logger.info("Claude stage 3/3: final synthesis [%s]", channel_label)
            final_summary = self._synthesize_final(
                topics_analysis,
                profiles_analysis,
                period_from,
                period_to,
                topics_count=len(topics_by_query),
                profile_posts_count=len(profile_posts),
                channel_label=channel_label,
                channel_id=channel_id,
            )
            summary_sections = parse_summary_sections(final_summary)
            if not any(s.strip() for s in summary_sections[1:]):
                logger.warning(
                    "Final summary missing <<<SECTION:NN>>> markers; "
                    "fallback parser used — check weekly_final_synthesis prompt",
                )
        except Exception as exc:
            logger.exception("Claude weekly analysis failed: %s", exc)
            success = False
            error_message = str(exc)
            if not final_summary:
                final_summary = (
                    f"Claude analysis failed at stage: {exc}\n\n"
                    f"Topics analysis length: {len(topics_analysis)}\n"
                    f"Profiles analysis length: {len(profiles_analysis)}"
                )

        if not summary_sections and final_summary:
            summary_sections = parse_summary_sections(final_summary)

        return WeeklySummary(
            run_at=run_at,
            period_start=period_start,
            period_end=period_end,
            total_posts=total_posts_in_pipeline,
            summary_text=final_summary,
            summary_sections=summary_sections,
            topics_analysis=topics_analysis,
            profiles_analysis=profiles_analysis,
            claude_model=self._settings.claude_model,
            success=success,
            error_message=error_message,
        )

    def _analyze_weekly_x(
        self,
        topics_by_query: dict[str, list[NormalizedPost]],
        profile_posts: list[NormalizedPost],
        period_start: datetime,
        period_end: datetime,
        *,
        total_posts_in_pipeline: int,
        channel_label: str,
        channel_id: str = "x_ukr",
    ) -> WeeklySummary:
        """Single Claude call for X: topics (+ optional profiles) → 11-section summary."""
        run_at = utc_now()
        period_from, period_to = period_date_labels(self._settings.report_timezone)
        final_summary = ""
        summary_sections: list[str] = []
        error_message: str | None = None
        success = True
        prompt_name = _X_WEEKLY_PROMPT_BY_CHANNEL.get(channel_id, X_WEEKLY_PROMPT)
        scope = (
            f"теми + {len(profile_posts)} постів з профілів"
            if channel_id == "x_en" and profile_posts
            else "лише пошукові теми X"
        )
        skip_note = (
            f"Канал «{channel_label}»: один етап Claude ({prompt_name}), {scope}."
        )

        try:
            logger.info(
                "Claude 1/1: X weekly [%s] (%d themes, %d profile posts)",
                channel_label,
                len(topics_by_query),
                len(profile_posts),
            )
            final_summary = self._analyze_x_weekly(
                topics_by_query,
                profile_posts,
                period_start,
                period_end,
                period_from,
                period_to,
                channel_label=channel_label,
                channel_id=channel_id,
            )
            summary_sections = parse_summary_sections(final_summary)
            if not any(s.strip() for s in summary_sections[1:]):
                logger.warning(
                    "X summary missing <<<SECTION:NN>>> markers; "
                    "fallback parser used — check %s",
                    prompt_name,
                )
        except Exception as exc:
            logger.exception("Claude X weekly analysis failed: %s", exc)
            success = False
            error_message = str(exc)
            if not final_summary:
                final_summary = f"Claude X analysis failed: {exc}"

        if not summary_sections and final_summary:
            summary_sections = parse_summary_sections(final_summary)

        return WeeklySummary(
            run_at=run_at,
            period_start=period_start,
            period_end=period_end,
            total_posts=total_posts_in_pipeline,
            summary_text=final_summary,
            summary_sections=summary_sections,
            topics_analysis=skip_note,
            profiles_analysis=skip_note,
            claude_model=self._settings.claude_model,
            success=success,
            error_message=error_message,
        )

    def _analyze_x_weekly(
        self,
        topics_by_query: dict[str, list[NormalizedPost]],
        profile_posts: list[NormalizedPost],
        period_start: datetime,
        period_end: datetime,
        period_from,
        period_to,
        *,
        channel_label: str,
        channel_id: str = "x_ukr",
    ) -> str:
        prompt_file = _X_WEEKLY_PROMPT_BY_CHANNEL.get(channel_id, X_WEEKLY_PROMPT)
        template = (prompts_dir() / prompt_file).read_text(encoding="utf-8")
        top_n = self._settings.x_top_posts_per_topic
        is_en = channel_id == "x_en"
        block_by_query = x_theme_block_by_query(channel_id)
        theme_blocks = x_theme_blocks(channel_id)
        default_block = "Other" if is_en else "Інше"
        themes = [
            {
                "search_query": query,
                "theme_block": block_by_query.get(query, default_block),
                "posts_count": len(posts),
                "top_posts": [_post_summary(p) for p in posts],
            }
            for query, posts in topics_by_query.items()
        ]
        payload = {
            "platform": "twitter_x",
            "channel": channel_label,
            "channel_id": channel_id,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "period_label": f"{period_from} — {period_to}",
            "period_days": self._settings.x_days_back,
            "language": "english" if is_en else "ukrainian",
            "filters": {
                "min_likes_or_reposts": f">={self._settings.x_min_likes} likes OR "
                f">={self._settings.x_min_reposts} reposts",
                "exclude_replies": True,
                "original_posts_only": True,
                "tweet_language_apify": "en" if is_en else "uk",
                "text_language_check_python": not is_en,
            },
            "top_per_theme": top_n,
            "max_posts_total": top_n * len(themes),
            "theme_blocks": theme_blocks,
            "themes": themes,
        }
        if is_en:
            labels = x_profile_labels_display(channel_id)
            payload["tracked_profiles"] = labels
            payload["profile_posts"] = [_post_summary(p) for p in profile_posts]
            payload["top_per_profile"] = top_n
            payload["max_profile_posts_total"] = top_n * max(len(labels), 1)
            payload["profile_labels_by_handle"] = x_profile_labels(channel_id)

        title = (
            "Дані: EN X — 3 теми + 5 профілів × топ-пости"
            if is_en
            else "Дані: UA X — 10 тематичних запитів × топ-пости"
        )
        market = "US/global B2B" if is_en else "UA"
        blocks_hint = "3 блоках" if is_en else "4 блоках"
        extra_profiles = ""
        if is_en and profile_posts:
            extra_profiles = (
                f" Також проаналізуй **{len(profile_posts)}** твітів з "
                f"**5 профілів** (profile_posts + tracked_profiles). "
                "Порівняй теми пошуку vs thought leaders. "
            )
        prompt = self._wrap_prompt(
            template,
            title=title,
            payload=payload,
            extra=(
                f"Канал: **{channel_label}** ({market} X, {self._settings.x_days_back} дн.). "
                f"Проаналізуй **{len(themes)}** тем у **{blocks_hint}** (theme_blocks). "
                f"У кожній темі до **{top_n}** твітів.{extra_profiles} "
                "Фокус dabud.ai: GEO / AI search / B2B. "
                "Виведи **лише** 11 розділів з маркерами <<<SECTION:NN>>> **українською**."
            ),
        )
        return self._run_claude(prompt)

    def _threads_prompts(self, channel_id: str) -> tuple[str, str, str]:
        return _THREADS_PROMPTS_BY_CHANNEL.get(
            channel_id,
            _THREADS_PROMPTS_BY_CHANNEL["threads_ukr"],
        )

    def _analyze_topics(
        self,
        topics_by_query: dict[str, list[NormalizedPost]],
        period_start: datetime,
        period_end: datetime,
        period_from,
        period_to,
        *,
        channel_label: str = "Social trends",
        channel_id: str = "threads_ukr",
    ) -> str:
        topics_prompt, _, _ = self._threads_prompts(channel_id)
        template = (prompts_dir() / topics_prompt).read_text(encoding="utf-8")
        themes = [
            {
                "search_query": query,
                "posts_count": len(posts),
                "top_posts": [_post_summary(p) for p in posts],
            }
            for query, posts in topics_by_query.items()
        ]
        payload = {
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "period_label": f"{period_from} — {period_to}",
            "channel": channel_label,
            "top_per_theme": self._settings.top_posts_per_topic,
            "themes": themes,
        }
        prompt = self._wrap_prompt(
            template,
            title="Дані: топ пости по кожній темі пошуку",
            payload=payload,
            extra=(
                f"Канал: **{channel_label}**. "
                f"Проаналізуй **{len(themes)}** тем окремо. "
                f"У кожній темі до {self._settings.top_posts_per_topic} постів."
            ),
        )
        return self._run_claude(prompt)

    def _analyze_profiles(
        self,
        profile_posts: list[NormalizedPost],
        period_start: datetime,
        period_end: datetime,
        period_from,
        period_to,
        *,
        channel_label: str = "Social trends",
        channel_id: str = "threads_ukr",
    ) -> str:
        _, profiles_prompt, _ = self._threads_prompts(channel_id)
        template = (prompts_dir() / profiles_prompt).read_text(encoding="utf-8")
        payload = {
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "period_label": f"{period_from} — {period_to}",
            "channel": channel_label,
            "profiles": [_post_summary(p) for p in profile_posts],
            "total_profile_posts": len(profile_posts),
        }
        prompt = self._wrap_prompt(
            template,
            title="Дані: пости з відстежуваних профілів за тиждень",
            payload=payload,
            extra=(
                f"Канал: **{channel_label}**. "
                f"Усього постів з профілів для аналізу: {len(profile_posts)}."
            ),
        )
        return self._run_claude(prompt)

    def _synthesize_final(
        self,
        topics_analysis: str,
        profiles_analysis: str,
        period_from,
        period_to,
        *,
        topics_count: int,
        profile_posts_count: int,
        channel_label: str = "Social trends",
        channel_id: str = "threads_ukr",
    ) -> str:
        _, _, final_prompt = self._threads_prompts(channel_id)
        template = (prompts_dir() / final_prompt).read_text(encoding="utf-8")
        prompt = (
            f"{template}\n\n"
            f"---\n\n"
            f"## Метадані\n"
            f"Канал: {channel_label}\n"
            f"Період: {period_from} — {period_to}\n"
            f"Тем пошуку: {topics_count}\n"
            f"Постів з профілів у аналізі: {profile_posts_count}\n\n"
            f"---\n\n"
            f"## Аналіз 1: Теми пошуку\n\n"
            f"{topics_analysis}\n\n"
            f"---\n\n"
            f"## Аналіз 2: Профілі / джерела акаунтів\n\n"
            f"{profiles_analysis}\n"
        )
        return self._run_claude(prompt)

    def _wrap_prompt(
        self,
        template: str,
        *,
        title: str,
        payload: dict,
        extra: str,
    ) -> str:
        return (
            f"{template}\n\n"
            f"---\n\n"
            f"## {title}\n\n"
            f"{extra}\n\n"
            f"```json\n{json.dumps(payload, ensure_ascii=False, indent=2, default=str)}\n```"
        )

    def _run_claude(self, prompt: str) -> str:
        env = os.environ.copy()
        env["CLAUDE_CODE_OAUTH_TOKEN"] = self._settings.claude_code_oauth_token

        cmd = [
            "claude",
            "-p",
            "--model",
            self._settings.claude_model,
            "--output-format",
            "text",
        ]
        logger.info(
            "Running Claude CLI | model=%s | prompt_chars=%d",
            self._settings.claude_model,
            len(prompt),
        )
        # Windows: text=True uses cp1251 and breaks on Ukrainian / Unicode in posts
        result = subprocess.run(
            cmd,
            input=prompt.encode("utf-8"),
            capture_output=True,
            env=env,
            timeout=1200,
            check=False,
        )
        if result.returncode != 0:
            stderr = (result.stderr or b"").decode("utf-8", errors="replace").strip()
            raise RuntimeError(
                f"Claude CLI exit code {result.returncode}: {stderr or 'unknown error'}",
            )
        output = (result.stdout or b"").decode("utf-8", errors="replace").strip()
        if not output:
            raise RuntimeError("Claude CLI returned empty output")
        return output


def _post_summary(post: NormalizedPost) -> dict:
    return {
        "id": post.id,
        "platform": post.platform,
        "source_type": post.source_type,
        "source_name": post.source_name,
        "author_username": post.author_username,
        "post_url": post.post_url,
        "text": post.text or "",
        "created_at": post.created_at.isoformat() if post.created_at else None,
        "likes_count": post.likes_count,
        "replies_count": post.replies_count,
        "reposts_count": post.reposts_count,
        "views_count": post.views_count,
        "popularity_score": post.popularity_score,
        "topic_query": post.topic_query,
    }
