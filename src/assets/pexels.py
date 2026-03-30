"""Pexels stock photo/video API client.

Free API, requires key. Search by scene description keywords.
"""

from __future__ import annotations

import logging
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

PEXELS_API_URL = "https://api.pexels.com/v1"
PEXELS_VIDEO_URL = "https://api.pexels.com/videos"


async def search_photos(
    query: str,
    api_key: str,
    client: httpx.AsyncClient,
    per_page: int = 5,
) -> list[dict]:
    """Search Pexels for photos matching a query.

    Returns list of {url, width, height, photographer} dicts.
    Returns empty list on failure (logged, not raised).
    """
    if not api_key:
        logger.warning("Pexels API key not set")
        return []

    try:
        response = await client.get(
            f"{PEXELS_API_URL}/search",
            params={"query": query, "per_page": per_page, "orientation": "portrait"},
            headers={"Authorization": api_key},
            timeout=10.0,
        )
        response.raise_for_status()

        data = response.json()
        photos = []
        min_width = 1080  # Match video width for Ken Burns without pixelation
        for photo in data.get("photos", []):
            src = photo.get("src", {})
            width = photo.get("width", 0)
            height = photo.get("height", 0)

            # Prefer original resolution, skip low-res images
            url = src.get("original", src.get("large2x", ""))
            if width < min_width and height < min_width:
                continue

            photos.append({
                "url": url,
                "width": width,
                "height": height,
                "photographer": photo.get("photographer", ""),
                "pexels_url": photo.get("url", ""),
            })

        logger.info(
            "Pexels search complete",
            extra={"query": query, "results": len(photos)},
        )
        return photos

    except (httpx.HTTPStatusError, httpx.RequestError, Exception) as e:
        logger.warning(
            "Pexels search failed",
            extra={"query": query, "error": str(e)},
        )
        return []


async def download_photo(
    photo_url: str,
    output_path: Path,
    client: httpx.AsyncClient,
) -> Path | None:
    """Download a photo from Pexels to local path.

    Returns output path on success, None on failure.
    """
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)

        response = await client.get(photo_url, timeout=15.0, follow_redirects=True)
        response.raise_for_status()

        output_path.write_bytes(response.content)

        logger.info(
            "Photo downloaded",
            extra={"url": photo_url[:80], "output": str(output_path)},
        )
        return output_path

    except (httpx.HTTPStatusError, httpx.RequestError, Exception) as e:
        logger.warning(
            "Photo download failed",
            extra={"url": photo_url[:80], "error": str(e)},
        )
        return None
