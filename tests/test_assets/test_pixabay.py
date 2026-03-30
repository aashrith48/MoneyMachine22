"""Tests for Pixabay stock photo client."""

from __future__ import annotations

import httpx
import respx

from src.assets.pixabay import search_photos

SAMPLE_RESPONSE = {
    "hits": [
        {
            "largeImageURL": "https://pixabay.com/get/large.jpg",
            "webformatURL": "https://pixabay.com/get/web.jpg",
            "imageWidth": 1920,
            "imageHeight": 1080,
            "user": "photographer1",
            "pageURL": "https://pixabay.com/photos/1/",
        },
    ],
}


class TestSearchPhotos:
    @respx.mock
    async def test_success(self) -> None:
        respx.get("https://pixabay.com/api/").mock(
            return_value=httpx.Response(200, json=SAMPLE_RESPONSE)
        )

        async with httpx.AsyncClient() as client:
            results = await search_photos("sanctions", "test-key", client)

        assert len(results) == 1
        assert results[0]["user"] == "photographer1"

    async def test_no_api_key(self) -> None:
        async with httpx.AsyncClient() as client:
            results = await search_photos("test", "", client)
        assert results == []

    @respx.mock
    async def test_empty(self) -> None:
        respx.get("https://pixabay.com/api/").mock(
            return_value=httpx.Response(200, json={"hits": []})
        )
        async with httpx.AsyncClient() as client:
            results = await search_photos("x", "key", client)
        assert results == []
