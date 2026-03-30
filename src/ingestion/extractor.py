"""Article content extractor.

Fetches full article HTML via httpx, extracts readable text using readability-lxml.
Sanitizes HTML before storing (security: untrusted input).
Uses rotating User-Agent and retry logic via http_utils.
"""

from __future__ import annotations

import logging
from html import escape

import httpx
from readability import Document

from src.ingestion.http_utils import RetryableHTTPError, resilient_get

logger = logging.getLogger(__name__)


async def extract_content(
    url: str,
    client: httpx.AsyncClient,
    user_agent: str = "",
    timeout: float = 10.0,
) -> str | None:
    """Fetch and extract readable text from a URL.

    Returns extracted text content, or None on failure (logged, not raised).
    Uses rotating User-Agent and retries on 429/5xx/timeouts.
    """
    try:
        response = await resilient_get(
            client,
            url,
            timeout=timeout,
        )

        html = response.text
        if not html or len(html) < 100:
            logger.warning(
                "Empty or very short HTML response",
                extra={"url": url, "length": len(html) if html else 0},
            )
            return None

        doc = Document(html)
        content = doc.summary()

        # Strip HTML tags for plain text storage
        text = _strip_html(content)

        if not text or len(text.strip()) < 50:
            logger.warning(
                "Extracted content too short",
                extra={"url": url, "length": len(text) if text else 0},
            )
            return None

        logger.info(
            "Content extracted",
            extra={"url": url, "length": len(text)},
        )
        return text.strip()

    except (httpx.TimeoutException, RetryableHTTPError) as e:
        logger.warning(
            "Content extraction failed after retries",
            extra={"url": url, "error": str(e)},
        )
        return None

    except httpx.HTTPStatusError as e:
        logger.warning(
            "Content extraction HTTP error",
            extra={"url": url, "status": e.response.status_code},
        )
        return None

    except Exception as e:
        logger.warning(
            "Content extraction failed",
            extra={"url": url, "error": str(e)},
        )
        return None


def _strip_html(html: str) -> str:
    """Strip HTML tags to get plain text. Basic but sufficient for storage."""
    import re

    # Remove script and style elements
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.DOTALL | re.IGNORECASE)
    # Remove HTML tags
    text = re.sub(r"<[^>]+>", " ", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text)
    return text.strip()
