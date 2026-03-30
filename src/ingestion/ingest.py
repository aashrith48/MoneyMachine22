"""Ingestion orchestrator.

Single entry point for the ingestion stage: fetches from all sources concurrently,
deduplicates, filters, and writes JSON output.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

import httpx

from src.config import Settings
from src.ingestion.dedup import deduplicate_articles, filter_articles
from src.ingestion.extractor import extract_content
from src.ingestion.gdelt import fetch_gdelt
from src.ingestion.http_utils import build_client
from src.ingestion.newsapi import fetch_newsapi
from src.ingestion.rss import fetch_rss_feeds
from src.models import IngestionResult, IngestionStats, RawArticle, SourceError
from src.storage.json_store import raw_articles_path, write_json

logger = logging.getLogger(__name__)


async def run_ingestion(
    run_id: str,
    date: str,
    settings: Settings,
) -> Path:
    """Run the full ingestion pipeline.

    1. Fetch from all sources concurrently (RSS, NewsAPI, GDELT)
    2. Extract full content for articles with short content
    3. Deduplicate by title similarity
    4. Filter by min length and max age
    5. Write IngestionResult to JSON

    Returns the path to the output JSON file.
    """
    all_articles: list[RawArticle] = []
    all_errors: list[SourceError] = []
    sources_succeeded = 0
    sources_failed = 0

    async with build_client() as client:
        # Fetch from all sources concurrently
        rss_task = fetch_rss_feeds(settings.sources.rss_feeds, client)
        newsapi_task = fetch_newsapi(
            settings.sources.newsapi, settings.newsapi_key, client
        )
        gdelt_task = fetch_gdelt(settings.sources.gdelt, client)

        results = await asyncio.gather(
            rss_task, newsapi_task, gdelt_task,
            return_exceptions=True,
        )

        source_names = ["RSS", "NewsAPI", "GDELT"]
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                all_errors.append(
                    SourceError(
                        source_name=source_names[i],
                        error_type="fatal_error",
                        message=str(result),
                    )
                )
                sources_failed += 1
                logger.error(
                    "Source fetch failed",
                    extra={"source": source_names[i], "error": str(result)},
                )
            else:
                articles, errors = result
                all_articles.extend(articles)
                all_errors.extend(errors)
                if errors:
                    sources_failed += 1
                else:
                    sources_succeeded += 1

        total_fetched = len(all_articles)

        # Extract full content for articles with short content
        articles_needing_content = [
            a for a in all_articles
            if len(a.content) < settings.sources.ingestion.min_article_length
        ]

        if articles_needing_content:
            logger.info(
                "Extracting content for short articles",
                extra={"count": len(articles_needing_content)},
            )
            enriched = await _enrich_articles(
                articles_needing_content, client, settings
            )
            # Replace short articles with enriched versions
            short_ids = {a.id for a in articles_needing_content}
            all_articles = [
                a for a in all_articles if a.id not in short_ids
            ] + enriched

        # Deduplicate
        deduped = deduplicate_articles(
            all_articles,
            threshold=settings.sources.ingestion.dedup_title_threshold,
        )

        # Filter
        filtered = filter_articles(
            deduped,
            min_length=settings.sources.ingestion.min_article_length,
            max_age_hours=settings.sources.ingestion.max_article_age_hours,
        )

    # Build result
    result = IngestionResult(
        run_id=run_id,
        date=date,
        articles=filtered,
        source_errors=all_errors,
        stats=IngestionStats(
            total_fetched=total_fetched,
            after_dedup=len(deduped),
            after_filtering=len(filtered),
            sources_succeeded=sources_succeeded,
            sources_failed=sources_failed,
        ),
    )

    # Write output
    output_path = raw_articles_path(date, run_id)
    write_json(output_path, result)

    logger.info(
        "Ingestion complete",
        extra={
            "run_id": run_id,
            "total_fetched": total_fetched,
            "after_dedup": len(deduped),
            "after_filtering": len(filtered),
            "output": str(output_path),
        },
    )

    return output_path


async def _enrich_articles(
    articles: list[RawArticle],
    client: httpx.AsyncClient,
    settings: Settings,
) -> list[RawArticle]:
    """Attempt to extract full content for articles with short content."""
    enriched: list[RawArticle] = []

    for article in articles:
        content = await extract_content(
            article.url,
            client,
            user_agent=settings.sources.scraper.user_agent,
            timeout=float(settings.sources.scraper.timeout_seconds),
        )

        if content and len(content) > len(article.content):
            # Create new article with enriched content (frozen model — new instance)
            enriched.append(
                RawArticle(
                    id=article.id,
                    title=article.title,
                    url=article.url,
                    source_name=article.source_name,
                    source_tier=article.source_tier,
                    published_at=article.published_at,
                    content=content,
                    category=article.category,
                    fetched_at=article.fetched_at,
                )
            )
        else:
            enriched.append(article)

    return enriched
