"""Article deduplication and filtering.

Uses rapidfuzz for fuzzy title matching. Keeps highest-tier source on conflict.
Filters by minimum content length and maximum article age.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from rapidfuzz import fuzz

from src.models import RawArticle

logger = logging.getLogger(__name__)


def deduplicate_articles(
    articles: list[RawArticle],
    threshold: int = 85,
) -> list[RawArticle]:
    """Remove duplicate articles based on fuzzy title matching.

    When duplicates are found, keeps the article from the highest-tier source
    (lowest tier number = highest priority). If same tier, keeps the one with
    more content.
    """
    if not articles:
        return []

    # Sort by tier (ascending) then content length (descending) for priority
    sorted_articles = sorted(
        articles,
        key=lambda a: (a.source_tier, -len(a.content)),
    )

    kept: list[RawArticle] = []
    kept_titles: list[str] = []

    for article in sorted_articles:
        is_duplicate = False
        for existing_title in kept_titles:
            similarity = fuzz.ratio(article.title.lower(), existing_title.lower())
            if similarity >= threshold:
                is_duplicate = True
                break

        if not is_duplicate:
            kept.append(article)
            kept_titles.append(article.title)

    removed_count = len(articles) - len(kept)
    if removed_count > 0:
        logger.info(
            "Dedup complete",
            extra={
                "input": len(articles),
                "kept": len(kept),
                "removed": removed_count,
                "threshold": threshold,
            },
        )

    return kept


def filter_articles(
    articles: list[RawArticle],
    min_length: int = 200,
    max_age_hours: int = 24,
) -> list[RawArticle]:
    """Filter articles by minimum content length and maximum age.

    Drops short articles with a warning log.
    Does not pass empty/short articles downstream — wastes API calls.
    """
    now = datetime.now(tz=timezone.utc)
    cutoff = now - timedelta(hours=max_age_hours)
    kept: list[RawArticle] = []

    for article in articles:
        # Filter by content length
        if len(article.content) < min_length:
            logger.warning(
                "Article dropped: content too short",
                extra={
                    "title": article.title[:80],
                    "length": len(article.content),
                    "min_length": min_length,
                },
            )
            continue

        # Filter by age (if published_at is available and parseable)
        if article.published_at:
            try:
                # Handle various date formats
                published = _parse_date(article.published_at)
                if published and published < cutoff:
                    logger.info(
                        "Article dropped: too old",
                        extra={
                            "title": article.title[:80],
                            "published_at": article.published_at,
                        },
                    )
                    continue
            except (ValueError, TypeError):
                pass  # If we can't parse the date, keep the article

        kept.append(article)

    filtered_count = len(articles) - len(kept)
    if filtered_count > 0:
        logger.info(
            "Filter complete",
            extra={
                "input": len(articles),
                "kept": len(kept),
                "filtered": filtered_count,
            },
        )

    return kept


def _parse_date(date_str: str) -> datetime | None:
    """Try to parse a date string in common formats."""
    from email.utils import parsedate_to_datetime

    # Try RFC 2822 (common in RSS)
    try:
        return parsedate_to_datetime(date_str)
    except (ValueError, TypeError):
        pass

    # Try ISO 8601
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError):
        pass

    return None
