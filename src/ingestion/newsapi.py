"""NewsAPI fetcher.

Fetches articles from NewsAPI.org. Handles 429 rate limit (100 req/day free tier)
by logging and skipping — no retry on rate limit.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime

import httpx

from src.config import NewsApiConfig
from src.models import RawArticle, SourceError

logger = logging.getLogger(__name__)

NEWSAPI_BASE_URL = "https://newsapi.org/v2"


def _article_id(url: str) -> str:
    """Generate a deterministic article ID from URL."""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]


def _parse_newsapi_articles(
    data: dict,
) -> list[RawArticle]:
    """Parse NewsAPI response into RawArticle models."""
    articles: list[RawArticle] = []
    now = datetime.now().isoformat()

    for item in data.get("articles", []):
        url = item.get("url", "")
        if not url:
            continue

        source_name = item.get("source", {}).get("name", "NewsAPI")

        articles.append(
            RawArticle(
                id=_article_id(url),
                title=item.get("title", ""),
                url=url,
                source_name=source_name,
                source_tier=2,
                published_at=item.get("publishedAt", ""),
                content=item.get("content", "") or item.get("description", ""),
                category="newsapi",
                fetched_at=now,
            )
        )

    return articles


async def fetch_newsapi(
    config: NewsApiConfig,
    api_key: str,
    client: httpx.AsyncClient,
) -> tuple[list[RawArticle], list[SourceError]]:
    """Fetch articles from NewsAPI.

    Handles 429 rate limit gracefully — logs and returns empty, no retry.
    """
    if not config.enabled:
        return [], []

    if not api_key:
        return [], [
            SourceError(
                source_name="NewsAPI",
                error_type="config_error",
                message="NEWSAPI_KEY not set",
            )
        ]

    all_articles: list[RawArticle] = []
    all_errors: list[SourceError] = []
    rate_limited = False

    headers = {"X-Api-Key": api_key}

    # Fetch by queries
    for query_config in config.queries:
        try:
            params = {
                "q": query_config.get("q", ""),
                "language": query_config.get("language", "en"),
                "sortBy": query_config.get("sort_by", "relevancy"),
                "pageSize": str(config.max_results_per_query),
            }

            response = await client.get(
                f"{NEWSAPI_BASE_URL}/everything",
                params=params,
                headers=headers,
                timeout=10.0,
            )

            if response.status_code == 429:
                logger.warning(
                    "NewsAPI rate limit hit (100 req/day free tier)",
                    extra={"query": params["q"]},
                )
                all_errors.append(
                    SourceError(
                        source_name="NewsAPI",
                        error_type="rate_limit",
                        message="429 rate limit — 100 req/day free tier exhausted",
                    )
                )
                rate_limited = True
                break  # Stop all queries — rate limit is per-key, not per-query

            response.raise_for_status()
            data = response.json()
            articles = _parse_newsapi_articles(data)
            all_articles.extend(articles)

            logger.info(
                "NewsAPI query fetched",
                extra={
                    "query": params["q"],
                    "articles": len(articles),
                },
            )

        except httpx.HTTPStatusError as e:
            all_errors.append(
                SourceError(
                    source_name="NewsAPI",
                    error_type="http_error",
                    message=f"HTTP {e.response.status_code} for query: {query_config}",
                )
            )
            logger.warning(
                "NewsAPI HTTP error",
                extra={"error": str(e)},
            )

        except (httpx.RequestError, Exception) as e:
            all_errors.append(
                SourceError(
                    source_name="NewsAPI",
                    error_type="request_error",
                    message=str(e),
                )
            )
            logger.warning(
                "NewsAPI request error",
                extra={"error": str(e)},
            )

    # Fetch by categories (skip if already rate limited)
    for category in config.categories:
        if rate_limited:
            break
        try:
            params = {
                "category": category,
                "language": "en",
                "pageSize": str(config.max_results_per_query),
            }

            response = await client.get(
                f"{NEWSAPI_BASE_URL}/top-headlines",
                params=params,
                headers=headers,
                timeout=10.0,
            )

            if response.status_code == 429:
                logger.warning("NewsAPI rate limit hit on categories")
                rate_limited = True
                break

            response.raise_for_status()
            data = response.json()
            articles = _parse_newsapi_articles(data)
            all_articles.extend(articles)

        except (httpx.HTTPStatusError, httpx.RequestError, Exception) as e:
            all_errors.append(
                SourceError(
                    source_name="NewsAPI",
                    error_type="request_error",
                    message=f"Category {category}: {e}",
                )
            )

    logger.info(
        "NewsAPI ingestion complete",
        extra={"total_articles": len(all_articles), "errors": len(all_errors)},
    )

    return all_articles, all_errors
