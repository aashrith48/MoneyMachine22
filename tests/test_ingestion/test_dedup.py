"""Tests for dedup and filtering."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from src.ingestion.dedup import deduplicate_articles, filter_articles
from src.models import RawArticle


def _make_article(
    title: str = "Test Article",
    content: str = "x" * 300,
    source_tier: int = 1,
    published_at: str = "",
) -> RawArticle:
    return RawArticle(
        id=f"id-{hash(title) % 10000}",
        title=title,
        url=f"https://example.com/{hash(title) % 10000}",
        source_name="Test Source",
        source_tier=source_tier,
        published_at=published_at,
        content=content,
    )


class TestDeduplicateArticles:
    def test_no_duplicates(self) -> None:
        articles = [
            _make_article("EU Sanctions on Russia"),
            _make_article("NATO Arctic Expansion"),
            _make_article("China Taiwan Trade War"),
        ]
        result = deduplicate_articles(articles, threshold=85)
        assert len(result) == 3

    def test_exact_duplicates(self) -> None:
        articles = [
            _make_article("EU Sanctions on Russia", source_tier=1),
            _make_article("EU Sanctions on Russia", source_tier=2),
        ]
        result = deduplicate_articles(articles, threshold=85)
        assert len(result) == 1
        assert result[0].source_tier == 1  # Higher tier (lower number) kept

    def test_fuzzy_duplicates(self) -> None:
        articles = [
            _make_article("EU Imposes New Sanctions on Russia"),
            _make_article("EU Imposes New Sanctions on Russia Over Energy"),
        ]
        result = deduplicate_articles(articles, threshold=85)
        assert len(result) == 1

    def test_below_threshold_kept(self) -> None:
        articles = [
            _make_article("EU Sanctions on Russia"),
            _make_article("NATO Expands Arctic Operations"),
        ]
        result = deduplicate_articles(articles, threshold=85)
        assert len(result) == 2

    def test_empty_list(self) -> None:
        result = deduplicate_articles([], threshold=85)
        assert result == []

    def test_tier_preference(self) -> None:
        articles = [
            _make_article("Breaking: Sanctions Update", source_tier=2, content="short"),
            _make_article("Breaking: Sanctions Update", source_tier=1, content="longer content here"),
        ]
        result = deduplicate_articles(articles, threshold=85)
        assert len(result) == 1
        assert result[0].source_tier == 1


class TestFilterArticles:
    def test_filters_short_content(self) -> None:
        articles = [
            _make_article("Good Article", content="x" * 300),
            _make_article("Short Article", content="too short"),
        ]
        result = filter_articles(articles, min_length=200)
        assert len(result) == 1
        assert result[0].title == "Good Article"

    def test_filters_old_articles(self) -> None:
        now = datetime.now(tz=timezone.utc)
        old_date = (now - timedelta(hours=48)).isoformat()
        fresh_date = (now - timedelta(hours=2)).isoformat()

        articles = [
            _make_article("Fresh Article", published_at=fresh_date),
            _make_article("Old Article", published_at=old_date),
        ]
        result = filter_articles(articles, max_age_hours=24)
        assert len(result) == 1
        assert result[0].title == "Fresh Article"

    def test_keeps_articles_with_unparseable_dates(self) -> None:
        articles = [
            _make_article("No Date Article", published_at="not-a-date"),
        ]
        result = filter_articles(articles, max_age_hours=24)
        assert len(result) == 1  # Kept because date couldn't be parsed

    def test_keeps_articles_with_empty_dates(self) -> None:
        articles = [
            _make_article("No Date Article", published_at=""),
        ]
        result = filter_articles(articles, max_age_hours=24)
        assert len(result) == 1

    def test_empty_list(self) -> None:
        result = filter_articles([])
        assert result == []
