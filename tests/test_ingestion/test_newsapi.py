"""Tests for NewsAPI fetcher."""

from __future__ import annotations

import httpx
import respx

from src.config import NewsApiConfig
from src.ingestion.newsapi import fetch_newsapi

SAMPLE_RESPONSE = {
    "status": "ok",
    "totalResults": 2,
    "articles": [
        {
            "source": {"id": "bbc", "name": "BBC News"},
            "title": "Sanctions Escalate",
            "url": "https://bbc.com/sanctions",
            "publishedAt": "2026-03-28T10:00:00Z",
            "content": "The EU announced new sanctions targeting Russian energy exports.",
            "description": "Sanctions update from Brussels.",
        },
        {
            "source": {"id": None, "name": "Reuters"},
            "title": "Trade War Deepens",
            "url": "https://reuters.com/trade",
            "publishedAt": "2026-03-28T09:00:00Z",
            "content": "Trade tensions continue to escalate between major economies.",
            "description": "Global trade update.",
        },
    ],
}

CONFIG = NewsApiConfig(
    enabled=True,
    queries=[{"q": "geopolitics", "language": "en", "sort_by": "relevancy"}],
    categories=["politics"],
    max_results_per_query=20,
)


class TestFetchNewsapi:
    @respx.mock
    async def test_success(self) -> None:
        respx.get("https://newsapi.org/v2/everything").mock(
            return_value=httpx.Response(200, json=SAMPLE_RESPONSE)
        )
        respx.get("https://newsapi.org/v2/top-headlines").mock(
            return_value=httpx.Response(200, json=SAMPLE_RESPONSE)
        )

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_newsapi(CONFIG, "test-key", client)

        assert len(articles) == 4  # 2 from query + 2 from category
        assert len(errors) == 0
        assert articles[0].source_name == "BBC News"

    @respx.mock
    async def test_rate_limit_429(self) -> None:
        respx.get("https://newsapi.org/v2/everything").mock(
            return_value=httpx.Response(429)
        )

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_newsapi(CONFIG, "test-key", client)

        assert articles == []
        assert len(errors) == 1
        assert errors[0].error_type == "rate_limit"

    async def test_disabled(self) -> None:
        disabled_config = NewsApiConfig(enabled=False)

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_newsapi(disabled_config, "key", client)

        assert articles == []
        assert errors == []

    async def test_missing_api_key(self) -> None:
        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_newsapi(CONFIG, "", client)

        assert articles == []
        assert len(errors) == 1
        assert errors[0].error_type == "config_error"

    @respx.mock
    async def test_http_error(self) -> None:
        respx.get("https://newsapi.org/v2/everything").mock(
            return_value=httpx.Response(500)
        )
        respx.get("https://newsapi.org/v2/top-headlines").mock(
            return_value=httpx.Response(200, json={"status": "ok", "articles": []})
        )

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_newsapi(CONFIG, "test-key", client)

        assert len(errors) == 1
        assert errors[0].error_type == "http_error"
