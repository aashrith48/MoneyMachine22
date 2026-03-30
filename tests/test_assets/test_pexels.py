"""Tests for Pexels stock photo client."""

from __future__ import annotations

import httpx
import respx

from src.assets.pexels import search_photos

SAMPLE_RESPONSE = {
    "photos": [
        {
            "src": {"large2x": "https://images.pexels.com/photos/1/large2x.jpg", "original": "https://images.pexels.com/photos/1/original.jpg"},
            "width": 1920,
            "height": 1080,
            "photographer": "John Doe",
            "url": "https://www.pexels.com/photo/1/",
        },
    ],
}


class TestSearchPhotos:
    @respx.mock
    async def test_success(self) -> None:
        respx.get("https://api.pexels.com/v1/search").mock(
            return_value=httpx.Response(200, json=SAMPLE_RESPONSE)
        )

        async with httpx.AsyncClient() as client:
            results = await search_photos("sanctions", "test-key", client)

        assert len(results) == 1
        assert results[0]["photographer"] == "John Doe"

    @respx.mock
    async def test_empty_results(self) -> None:
        respx.get("https://api.pexels.com/v1/search").mock(
            return_value=httpx.Response(200, json={"photos": []})
        )

        async with httpx.AsyncClient() as client:
            results = await search_photos("nonexistent", "test-key", client)

        assert results == []

    async def test_no_api_key(self) -> None:
        async with httpx.AsyncClient() as client:
            results = await search_photos("test", "", client)

        assert results == []

    @respx.mock
    async def test_http_error(self) -> None:
        respx.get("https://api.pexels.com/v1/search").mock(
            return_value=httpx.Response(500)
        )

        async with httpx.AsyncClient() as client:
            results = await search_photos("test", "key", client)

        assert results == []
