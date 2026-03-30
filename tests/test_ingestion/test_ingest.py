"""Tests for ingestion orchestrator."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from src.config import (
    GdeltConfig,
    IngestionConfig,
    NewsApiConfig,
    RssFeedConfig,
    ScraperConfig,
    Settings,
    SourcesConfig,
)
from src.ingestion.ingest import run_ingestion
from src.models import IngestionResult, RawArticle, SourceError


def _make_articles(count: int, source: str = "Test") -> list[RawArticle]:
    from datetime import datetime, timezone
    now = datetime.now(tz=timezone.utc).isoformat()
    return [
        RawArticle(
            id=f"art-{i}",
            title=f"Article {i} from {source}",
            url=f"https://example.com/{source.lower()}/{i}",
            source_name=source,
            source_tier=1,
            content="x" * 300,
            published_at=now,
        )
        for i in range(count)
    ]


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    return Settings(
        newsapi_key="test-key",
        data_dir=tmp_path / "data",
        sources=SourcesConfig(
            rss_feeds=[
                RssFeedConfig(
                    name="Test Feed",
                    url="https://test.com/feed.xml",
                    tier=1,
                    category="world",
                ),
            ],
            newsapi=NewsApiConfig(enabled=True, queries=[{"q": "test"}]),
            gdelt=GdeltConfig(enabled=True, themes=["POLITICS"]),
            scraper=ScraperConfig(),
            ingestion=IngestionConfig(
                dedup_title_threshold=85,
                min_article_length=200,
                max_article_age_hours=24,
            ),
        ),
    )


class TestRunIngestion:
    @patch("src.ingestion.ingest.raw_articles_path")
    @patch("src.ingestion.ingest.fetch_gdelt")
    @patch("src.ingestion.ingest.fetch_newsapi")
    @patch("src.ingestion.ingest.fetch_rss_feeds")
    async def test_full_pipeline(
        self,
        mock_rss: AsyncMock,
        mock_newsapi: AsyncMock,
        mock_gdelt: AsyncMock,
        mock_path: AsyncMock,
        test_settings: Settings,
        tmp_path: Path,
    ) -> None:
        # Setup mocks
        mock_rss.return_value = (_make_articles(3, "RSS"), [])
        mock_newsapi.return_value = (_make_articles(2, "NewsAPI"), [])
        mock_gdelt.return_value = (_make_articles(2, "GDELT"), [])

        output_file = tmp_path / "articles.json"
        mock_path.return_value = output_file

        # Run
        result_path = await run_ingestion("run-001", "2026-03-28", test_settings)

        # Verify
        assert result_path == output_file
        assert output_file.exists()

        # Read back and verify
        result = IngestionResult.model_validate_json(
            output_file.read_text(encoding="utf-8")
        )
        assert result.run_id == "run-001"
        assert result.stats.total_fetched == 7
        assert len(result.articles) > 0

    @patch("src.ingestion.ingest.raw_articles_path")
    @patch("src.ingestion.ingest.fetch_gdelt")
    @patch("src.ingestion.ingest.fetch_newsapi")
    @patch("src.ingestion.ingest.fetch_rss_feeds")
    async def test_one_source_fails_others_continue(
        self,
        mock_rss: AsyncMock,
        mock_newsapi: AsyncMock,
        mock_gdelt: AsyncMock,
        mock_path: AsyncMock,
        test_settings: Settings,
        tmp_path: Path,
    ) -> None:
        mock_rss.return_value = (_make_articles(3, "RSS"), [])
        mock_newsapi.side_effect = Exception("NewsAPI crashed")
        mock_gdelt.return_value = (_make_articles(2, "GDELT"), [])

        output_file = tmp_path / "articles.json"
        mock_path.return_value = output_file

        result_path = await run_ingestion("run-001", "2026-03-28", test_settings)

        result = IngestionResult.model_validate_json(
            output_file.read_text(encoding="utf-8")
        )

        # RSS and GDELT articles should still be present
        assert result.stats.total_fetched == 5
        assert len(result.source_errors) >= 1

    @patch("src.ingestion.ingest.raw_articles_path")
    @patch("src.ingestion.ingest.fetch_gdelt")
    @patch("src.ingestion.ingest.fetch_newsapi")
    @patch("src.ingestion.ingest.fetch_rss_feeds")
    async def test_dedup_removes_duplicates(
        self,
        mock_rss: AsyncMock,
        mock_newsapi: AsyncMock,
        mock_gdelt: AsyncMock,
        mock_path: AsyncMock,
        test_settings: Settings,
        tmp_path: Path,
    ) -> None:
        # Same articles from two sources
        articles = [
            RawArticle(
                id="a1",
                title="EU Sanctions Update",
                url="https://bbc.com/sanctions",
                source_name="BBC",
                source_tier=1,
                content="x" * 300,
            ),
            RawArticle(
                id="a2",
                title="EU Sanctions Update",  # Same title
                url="https://reuters.com/sanctions",
                source_name="Reuters",
                source_tier=2,
                content="x" * 300,
            ),
        ]
        mock_rss.return_value = (articles, [])
        mock_newsapi.return_value = ([], [])
        mock_gdelt.return_value = ([], [])

        output_file = tmp_path / "articles.json"
        mock_path.return_value = output_file

        await run_ingestion("run-001", "2026-03-28", test_settings)

        result = IngestionResult.model_validate_json(
            output_file.read_text(encoding="utf-8")
        )

        assert result.stats.after_dedup == 1  # Dedup removed one
