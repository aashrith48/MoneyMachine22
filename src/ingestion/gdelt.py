"""GDELT DOC 2.0 API fetcher.

Fetches articles from GDELT's free API with theme and tone filtering.
Rate limit: 1 request per 5 seconds (enforced with delay between themes).
No API key needed.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime

import httpx

from src.config import GdeltConfig
from src.ingestion.http_utils import RetryableHTTPError, resilient_get
from src.models import RawArticle, SourceError

logger = logging.getLogger(__name__)

GDELT_DOC_API = "https://api.gdeltproject.org/api/v2/doc/doc"

# GDELT enforces 1 request per 5 seconds
RATE_LIMIT_DELAY = 5.0


def _article_id(url: str) -> str:
    """Generate a deterministic article ID from URL."""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]


def _parse_gdelt_articles(data: dict) -> list[RawArticle]:
    """Parse GDELT API response into RawArticle models."""
    articles: list[RawArticle] = []
    now = datetime.now().isoformat()

    for item in data.get("articles", []):
        url = item.get("url", "")
        if not url:
            continue

        # Filter to English articles only (GDELT returns all languages)
        language = item.get("language", "")
        if language and language.lower() != "english":
            continue

        articles.append(
            RawArticle(
                id=_article_id(url),
                title=item.get("title", ""),
                url=url,
                source_name=item.get("domain", "GDELT"),
                source_tier=2,
                published_at=item.get("seendate", ""),
                content=item.get("title", ""),  # GDELT only provides title, not body
                category="gdelt",
                fetched_at=now,
            )
        )

    return articles


async def fetch_gdelt(
    config: GdeltConfig,
    client: httpx.AsyncClient,
) -> tuple[list[RawArticle], list[SourceError]]:
    """Fetch articles from GDELT DOC 2.0 API.

    Queries by theme, filters by tone. Returns up to max_articles.
    Enforces 5-second delay between requests to respect rate limit.
    """
    if not config.enabled:
        return [], []

    all_articles: list[RawArticle] = []
    all_errors: list[SourceError] = []

    for i, theme in enumerate(config.themes):
        # Rate limit: wait 5 seconds between requests (skip first)
        if i > 0:
            await asyncio.sleep(RATE_LIMIT_DELAY)

        try:
            params = {
                "query": f"theme:{theme} sourcelang:english",
                "mode": "ArtList",
                "maxrecords": str(config.max_articles),
                "format": "json",
                "sort": "DateDesc",
                "timespan": "24h",
            }

            if config.min_tone != 0:
                params["query"] += f" tonelessthan:{abs(config.min_tone)}"

            # resilient_get handles 429/5xx retries with exponential backoff
            response = await resilient_get(
                client,
                GDELT_DOC_API,
                params=params,
                timeout=15.0,
            )

            # Check content-type — GDELT sometimes returns HTML on error
            content_type = response.headers.get("content-type", "")
            if "text/html" in content_type:
                all_errors.append(
                    SourceError(
                        source_name="GDELT",
                        error_type="html_response",
                        message=f"Got HTML instead of JSON for theme {theme}",
                    )
                )
                logger.warning(
                    "GDELT returned HTML instead of JSON",
                    extra={"theme": theme},
                )
                continue

            data = response.json()
            articles = _parse_gdelt_articles(data)
            all_articles.extend(articles)

            logger.info(
                "GDELT theme fetched",
                extra={"theme": theme, "articles": len(articles)},
            )

        except (httpx.HTTPStatusError, RetryableHTTPError) as e:
            all_errors.append(
                SourceError(
                    source_name="GDELT",
                    error_type="http_error",
                    message=f"HTTP error for theme {theme} (after retries): {e}",
                )
            )
            logger.warning(
                "GDELT HTTP error (after retries)",
                extra={"theme": theme, "error": str(e)},
            )

        except (httpx.RequestError, ValueError, Exception) as e:
            all_errors.append(
                SourceError(
                    source_name="GDELT",
                    error_type="request_error",
                    message=f"Theme {theme}: {e}",
                )
            )
            logger.warning(
                "GDELT request error",
                extra={"theme": theme, "error": str(e)},
            )

    logger.info(
        "GDELT ingestion complete",
        extra={"total_articles": len(all_articles), "errors": len(all_errors)},
    )

    return all_articles, all_errors
