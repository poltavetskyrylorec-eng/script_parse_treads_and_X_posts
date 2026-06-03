"""Apify actor execution with retries and dataset fetching."""

from __future__ import annotations

import logging
from typing import Any

from apify_client import ApifyClient
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

RETRYABLE_EXCEPTIONS = (ConnectionError, TimeoutError, OSError)


class ApifyRunner:
    """Run Apify actors asynchronously (call + wait) and read datasets."""

    def __init__(self, token: str) -> None:
        self._client = ApifyClient(token)

    @retry(
        retry=retry_if_exception_type(RETRYABLE_EXCEPTIONS),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=2, min=4, max=60),
        reraise=True,
    )
    def run_actor(self, actor_id: str, run_input: dict[str, Any]) -> list[dict[str, Any]]:
        """
        Start actor run, wait for completion, return dataset items.

        Uses actor().call() which polls until finished — avoids sync HTTP timeouts.
        """
        logger.info("Starting Apify actor: %s", actor_id)
        logger.debug("Actor input keys: %s", list(run_input.keys()))

        actor_client = self._client.actor(actor_id)
        run = actor_client.call(run_input=run_input)

        status = _run_attr(run, "status")
        dataset_id = _run_attr(run, "default_dataset_id", "defaultDatasetId")
        run_id = _run_attr(run, "id")
        if hasattr(status, "value"):
            status = status.value
        elif status is not None:
            status = str(status)

        logger.info(
            "Apify run finished | actor=%s run_id=%s status=%s dataset_id=%s",
            actor_id,
            run_id,
            status,
            dataset_id,
        )

        if status not in {"SUCCEEDED", "TIMED-OUT", "ABORTED"}:
            logger.warning("Unexpected Apify run status: %s", status)

        if not dataset_id:
            logger.error("No defaultDatasetId for actor %s run %s", actor_id, run_id)
            return []

        items = self._fetch_dataset_items(dataset_id)
        logger.info("Fetched %d items from dataset %s", len(items), dataset_id)
        return items

    @retry(
        retry=retry_if_exception_type(RETRYABLE_EXCEPTIONS),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=2, min=2, max=30),
        reraise=True,
    )
    def _fetch_dataset_items(self, dataset_id: str) -> list[dict[str, Any]]:
        dataset_client = self._client.dataset(dataset_id)
        return list(dataset_client.iterate_items())


def _run_attr(run: Any, *names: str) -> Any:
    """Read field from Apify Run model or legacy dict response."""
    if isinstance(run, dict):
        for name in names:
            if name in run:
                return run[name]
        return None
    for name in names:
        if hasattr(run, name):
            return getattr(run, name)
    return None
