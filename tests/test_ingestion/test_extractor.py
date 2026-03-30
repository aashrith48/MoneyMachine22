"""Tests for article content extractor."""

from __future__ import annotations

import httpx
import respx

from src.ingestion.extractor import _strip_html, extract_content

SAMPLE_HTML = """
<!DOCTYPE html>
<html>
<head><title>Test Article</title></head>
<body>
<article>
<h1>EU Sanctions Update</h1>
<p>The European Union announced a comprehensive new round of sanctions
targeting Russian energy exports. Officials said the measures would take
effect immediately and cover a wide range of energy sector activities.
This represents a significant escalation in the ongoing dispute.</p>
<p>Additional paragraphs with more content to ensure we pass the minimum
length threshold for extraction. The sanctions package includes asset
freezes and trade restrictions on major energy companies.</p>
</article>
</body>
</html>
"""


class TestExtractContent:
    @respx.mock
    async def test_success(self) -> None:
        respx.get("https://example.com/article").mock(
            return_value=httpx.Response(200, text=SAMPLE_HTML)
        )

        async with httpx.AsyncClient() as client:
            content = await extract_content("https://example.com/article", client)

        assert content is not None
        assert "sanctions" in content.lower()
        assert len(content) > 50

    @respx.mock
    async def test_timeout(self) -> None:
        respx.get("https://example.com/slow").mock(
            side_effect=httpx.ReadTimeout("timeout")
        )

        async with httpx.AsyncClient() as client:
            content = await extract_content(
                "https://example.com/slow", client, timeout=1.0
            )

        assert content is None

    @respx.mock
    async def test_http_error(self) -> None:
        respx.get("https://example.com/404").mock(
            return_value=httpx.Response(404)
        )

        async with httpx.AsyncClient() as client:
            content = await extract_content("https://example.com/404", client)

        assert content is None

    @respx.mock
    async def test_empty_html(self) -> None:
        respx.get("https://example.com/empty").mock(
            return_value=httpx.Response(200, text="<html></html>")
        )

        async with httpx.AsyncClient() as client:
            content = await extract_content("https://example.com/empty", client)

        assert content is None  # Too short after extraction


class TestStripHtml:
    def test_removes_tags(self) -> None:
        result = _strip_html("<p>Hello <b>world</b></p>")
        assert "Hello" in result
        assert "world" in result
        assert "<" not in result

    def test_removes_script_tags(self) -> None:
        result = _strip_html("<script>alert('xss')</script><p>Content</p>")
        assert "alert" not in result
        assert "Content" in result

    def test_collapses_whitespace(self) -> None:
        result = _strip_html("<p>Hello</p>   \n\n   <p>World</p>")
        assert "  " not in result
