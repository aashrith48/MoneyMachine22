"""Shared HTTP utilities for ingestion.

Provides rotating User-Agent headers and a pre-configured httpx client
with retry-capable request helpers for all ingestion fetchers.
"""

from __future__ import annotations

import logging
import random

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

# Realistic browser User-Agent strings (rotated per-request)
_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.2 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0",
]


def random_user_agent() -> str:
    """Return a random browser User-Agent string."""
    return random.choice(_USER_AGENTS)


def build_client(
    timeout: float = 15.0,
    max_connections: int = 10,
    max_keepalive: int = 5,
) -> httpx.AsyncClient:
    """Create a pre-configured httpx.AsyncClient with rotating UA and connection limits."""
    return httpx.AsyncClient(
        timeout=timeout,
        limits=httpx.Limits(
            max_connections=max_connections,
            max_keepalive_connections=max_keepalive,
        ),
        headers={"User-Agent": random_user_agent()},
        follow_redirects=True,
    )


class RetryableHTTPError(Exception):
    """Wraps an HTTP 5xx or 429 response for retry."""

    def __init__(self, status_code: int, url: str) -> None:
        self.status_code = status_code
        self.url = url
        super().__init__(f"HTTP {status_code} from {url}")


@retry(
    retry=retry_if_exception_type((RetryableHTTPError, httpx.TimeoutException)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=15),
    reraise=True,
)
async def resilient_get(
    client: httpx.AsyncClient,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    params: dict[str, str] | None = None,
    timeout: float | None = None,
) -> httpx.Response:
    """GET with automatic retry on 429, 5xx, and timeouts.

    Rotates User-Agent on each attempt. Raises original httpx exceptions
    for non-retryable errors (4xx except 429).
    """
    merged_headers = {"User-Agent": random_user_agent()}
    if headers:
        merged_headers.update(headers)

    response = await client.get(
        url,
        headers=merged_headers,
        params=params,
        timeout=timeout,
    )

    # Retry on 429 and 5xx
    if response.status_code == 429 or response.status_code >= 500:
        logger.warning(
            "Retryable HTTP error",
            extra={"url": url[:80], "status": response.status_code},
        )
        raise RetryableHTTPError(response.status_code, url)

    response.raise_for_status()
    return response