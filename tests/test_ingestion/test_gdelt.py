"""Tests for GDELT fetcher."""

from __future__ import annotations

import httpx
import respx

from src.config import GdeltConfig
from src.ingestion.gdelt import fetch_gdelt

SAMPLE_RESPONSE = {
    "articles": [
        {
            "url": "https://example.com/politics-1",
            "title": "Political Crisis in Region X",
            "domain": "example.com",
            "seendate": "20260328T100000Z",
        },
        {
            "url": "https://example.com/politics-2",
            "title": "Diplomatic Summit Results",
            "domain": "news.org",
            "seendate": "20260328T090000Z",
        },
    ]
}

CONFIG = GdeltConfig(
    enabled=True,
    themes=["POLITICS", "DIPLOMACY"],
    min_tone=-5.0,
    max_articles=30,
)


class TestFetchGdelt:
    @respx.mock
    async def test_success(self) -> None:
        respx.get("https://api.gdeltproject.org/api/v2/doc/doc").mock(
            return_value=httpx.Response(200, json=SAMPLE_RESPONSE)
        )

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_gdelt(CONFIG, client)

        # 2 articles per theme, 2 themes
        assert len(articles) == 4
        assert len(errors) == 0

    @respx.mock
    async def test_http_error_continues(self) -> None:
        """First theme returns 500 on all retry attempts, second theme succeeds."""
        call_count = 0

        def route_handler(request):
            nonlocal call_count
            call_count += 1
            # First 3 calls are retries for theme 1 (all fail with 500)
            if call_count <= 3:
                return httpx.Response(500)
            # Remaining calls succeed (theme 2)
            return httpx.Response(200, json=SAMPLE_RESPONSE)

        respx.get("https://api.gdeltproject.org/api/v2/doc/doc").mock(
            side_effect=route_handler
        )

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_gdelt(CONFIG, client)

        assert len(articles) == 2  # Second theme succeeded
        assert len(errors) == 1  # First theme failed after retries

    async def test_disabled(self) -> None:
        disabled_config = GdeltConfig(enabled=False)

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_gdelt(disabled_config, client)

        assert articles == []
        assert errors == []

    @respx.mock
    async def test_empty_response(self) -> None:
        respx.get("https://api.gdeltproject.org/api/v2/doc/doc").mock(
            return_value=httpx.Response(200, json={"articles": []})
        )

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_gdelt(CONFIG, client)

        assert articles == []
        assert errors == []
