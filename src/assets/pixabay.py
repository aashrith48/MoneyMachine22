"""Pixabay stock photo API client.

Free API, requires key. Fallback for Pexels when results are empty.
"""

from __future__ import annotations

import logging
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

PIXABAY_API_URL = "https://pixabay.com/api/"


async def search_photos(
    query: str,
    api_key: str,
    client: httpx.AsyncClient,
    per_page: int = 5,
) -> list[dict]:
    """Search Pixabay for photos matching a query.

    Returns list of {url, width, height, user} dicts.
    Returns empty list on failure.
    """
    if not api_key:
        logger.warning("Pixabay API key not set")
        return []

    try:
        response = await client.get(
            PIXABAY_API_URL,
            params={
                "key": api_key,
                "q": query,
                "per_page": per_page,
                "image_type": "photo",
                "orientation": "vertical",
                "safesearch": "true",
            },
            timeout=10.0,
        )
        response.raise_for_status()

        data = response.json()
        photos = []
        for hit in data.get("hits", []):
            photos.append({
                "url": hit.get("largeImageURL", hit.get("webformatURL", "")),
                "width": hit.get("imageWidth", 0),
                "height": hit.get("imageHeight", 0),
                "user": hit.get("user", ""),
                "pixabay_url": hit.get("pageURL", ""),
            })

        logger.info(
            "Pixabay search complete",
            extra={"query": query, "results": len(photos)},
        )
        return photos

    except (httpx.HTTPStatusError, httpx.RequestError, Exception) as e:
        logger.warning(
            "Pixabay search failed",
            extra={"query": query, "error": str(e)},
        )
        return []


async def download_photo(
    photo_url: str,
    output_path: Path,
    client: httpx.AsyncClient,
) -> Path | None:
    """Download a photo from Pixabay to local path."""
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)

        response = await client.get(photo_url, timeout=15.0, follow_redirects=True)
        response.raise_for_status()

        output_path.write_bytes(response.content)
        return output_path

    except (httpx.HTTPStatusError, httpx.RequestError, Exception) as e:
        logger.warning(
            "Pixabay download failed",
            extra={"url": photo_url[:80], "error": str(e)},
        )
        return None
