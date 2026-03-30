"""RSS feed fetcher.

Fetches articles from configured RSS feeds concurrently via asyncio.TaskGroup.
One failed feed logs error and continues — does not crash the pipeline.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from datetime import datetime

import feedparser
import httpx

from src.config import RssFeedConfig
from src.ingestion.http_utils import RetryableHTTPError, resilient_get
from src.models import RawArticle, SourceError

logger = logging.getLogger(__name__)


def _article_id(url: str) -> str:
    """Generate a deterministic article ID from URL."""
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]


def _parse_feed_entries(
    feed_data: feedparser.FeedParserDict,
    feed_config: RssFeedConfig,
) -> list[RawArticle]:
    """Parse feedparser entries into RawArticle models."""
    articles: list[RawArticle] = []
    now = datetime.now().isoformat()

    for entry in feed_data.entries:
        url = getattr(entry, "link", "")
        if not url:
            continue

        # Extract published date
        published = ""
        if hasattr(entry, "published"):
            published = entry.published
        elif hasattr(entry, "updated"):
            published = entry.updated

        # Extract content — RSS often has summary only
        content = ""
        if hasattr(entry, "content") and entry.content:
            content = entry.content[0].get("value", "")
        elif hasattr(entry, "summary"):
            content = entry.summary or ""

        articles.append(
            RawArticle(
                id=_article_id(url),
                title=getattr(entry, "title", ""),
                url=url,
                source_name=feed_config.name,
                source_tier=feed_config.tier,
                published_at=published,
                content=content,
                category=feed_config.category,
                fetched_at=now,
            )
        )

    return articles


async def fetch_single_feed(
    feed_config: RssFeedConfig,
    client: httpx.AsyncClient,
) -> tuple[list[RawArticle], SourceError | None]:
    """Fetch and parse a single RSS feed.

    Returns (articles, error). Error is None on success.
    """
    try:
        response = await resilient_get(client, feed_config.url, timeout=10.0)

        feed_data = feedparser.parse(response.text)

        if feed_data.bozo and not feed_data.entries:
            return [], SourceError(
                source_name=feed_config.name,
                error_type="parse_error",
                message=f"Feed parse error: {feed_data.bozo_exception}",
            )

        articles = _parse_feed_entries(feed_data, feed_config)

        logger.info(
            "RSS feed fetched",
            extra={
                "source": feed_config.name,
                "articles": len(articles),
            },
        )
        return articles, None

    except (httpx.HTTPStatusError, RetryableHTTPError) as e:
        error = SourceError(
            source_name=feed_config.name,
            error_type="http_error",
            message=str(e),
        )
        logger.warning(
            "RSS feed HTTP error (after retries)",
            extra={"source": feed_config.name, "error": str(e)},
        )
        return [], error

    except (httpx.RequestError, Exception) as e:
        error = SourceError(
            source_name=feed_config.name,
            error_type="request_error",
            message=str(e),
        )
        logger.warning(
            "RSS feed request error",
            extra={"source": feed_config.name, "error": str(e)},
        )
        return [], error


async def fetch_rss_feeds(
    feeds: list[RssFeedConfig],
    client: httpx.AsyncClient,
) -> tuple[list[RawArticle], list[SourceError]]:
    """Fetch articles from all configured RSS feeds concurrently.

    Uses asyncio.TaskGroup for concurrent fetching.
    One failed feed does not stop others.
    """
    all_articles: list[RawArticle] = []
    all_errors: list[SourceError] = []

    # Collect results from concurrent fetches
    results: list[tuple[list[RawArticle], SourceError | None]] = []

    async with asyncio.TaskGroup() as tg:
        tasks = [
            tg.create_task(fetch_single_feed(feed, client))
            for feed in feeds
        ]

    results = [task.result() for task in tasks]

    for articles, error in results:
        all_articles.extend(articles)
        if error is not None:
            all_errors.append(error)

    logger.info(
        "RSS ingestion complete",
        extra={
            "total_articles": len(all_articles),
            "feeds_succeeded": len(feeds) - len(all_errors),
            "feeds_failed": len(all_errors),
        },
    )

    return all_articles, all_errors
