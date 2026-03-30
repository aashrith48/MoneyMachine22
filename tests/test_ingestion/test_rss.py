"""Tests for RSS feed fetcher."""

from __future__ import annotations

import httpx
import pytest
import respx

from src.config import RssFeedConfig
from src.ingestion.rss import fetch_rss_feeds, fetch_single_feed

SAMPLE_RSS = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Test Feed</title>
    <item>
      <title>EU Sanctions Update</title>
      <link>https://example.com/sanctions</link>
      <description>New sanctions announced today.</description>
      <pubDate>Sat, 28 Mar 2026 10:00:00 GMT</pubDate>
    </item>
    <item>
      <title>NATO Arctic Expansion</title>
      <link>https://example.com/nato</link>
      <description>NATO expands in the Arctic region.</description>
      <pubDate>Sat, 28 Mar 2026 09:00:00 GMT</pubDate>
    </item>
  </channel>
</rss>"""

FEED_CONFIG = RssFeedConfig(
    name="Test Feed",
    url="https://example.com/feed.xml",
    tier=1,
    category="world",
)


class TestFetchSingleFeed:
    @respx.mock
    async def test_success(self) -> None:
        respx.get("https://example.com/feed.xml").mock(
            return_value=httpx.Response(200, text=SAMPLE_RSS)
        )

        async with httpx.AsyncClient() as client:
            articles, error = await fetch_single_feed(FEED_CONFIG, client)

        assert error is None
        assert len(articles) == 2
        assert articles[0].title == "EU Sanctions Update"
        assert articles[0].source_name == "Test Feed"
        assert articles[0].source_tier == 1

    @respx.mock
    async def test_http_error(self) -> None:
        respx.get("https://example.com/feed.xml").mock(
            return_value=httpx.Response(500)
        )

        async with httpx.AsyncClient() as client:
            articles, error = await fetch_single_feed(FEED_CONFIG, client)

        assert articles == []
        assert error is not None
        assert error.error_type == "http_error"

    @respx.mock
    async def test_connection_error(self) -> None:
        respx.get("https://example.com/feed.xml").mock(
            side_effect=httpx.ConnectError("Connection refused")
        )

        async with httpx.AsyncClient() as client:
            articles, error = await fetch_single_feed(FEED_CONFIG, client)

        assert articles == []
        assert error is not None
        assert error.error_type == "request_error"

    @respx.mock
    async def test_empty_feed(self) -> None:
        empty_rss = """<?xml version="1.0"?>
        <rss version="2.0"><channel><title>Empty</title></channel></rss>"""
        respx.get("https://example.com/feed.xml").mock(
            return_value=httpx.Response(200, text=empty_rss)
        )

        async with httpx.AsyncClient() as client:
            articles, error = await fetch_single_feed(FEED_CONFIG, client)

        assert articles == []
        assert error is None  # Empty feed is not an error


class TestFetchRssFeeds:
    @respx.mock
    async def test_multiple_feeds(self) -> None:
        feeds = [
            RssFeedConfig(name="Feed A", url="https://a.com/feed.xml", tier=1, category="world"),
            RssFeedConfig(name="Feed B", url="https://b.com/feed.xml", tier=2, category="politics"),
        ]

        respx.get("https://a.com/feed.xml").mock(
            return_value=httpx.Response(200, text=SAMPLE_RSS)
        )
        respx.get("https://b.com/feed.xml").mock(
            return_value=httpx.Response(200, text=SAMPLE_RSS)
        )

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_rss_feeds(feeds, client)

        assert len(articles) == 4  # 2 per feed
        assert len(errors) == 0

    @respx.mock
    async def test_one_feed_fails_others_continue(self) -> None:
        feeds = [
            RssFeedConfig(name="Good Feed", url="https://good.com/feed.xml", tier=1, category="world"),
            RssFeedConfig(name="Bad Feed", url="https://bad.com/feed.xml", tier=1, category="world"),
        ]

        respx.get("https://good.com/feed.xml").mock(
            return_value=httpx.Response(200, text=SAMPLE_RSS)
        )
        respx.get("https://bad.com/feed.xml").mock(
            return_value=httpx.Response(500)
        )

        async with httpx.AsyncClient() as client:
            articles, errors = await fetch_rss_feeds(feeds, client)

        assert len(articles) == 2  # From good feed only
        assert len(errors) == 1
        assert errors[0].source_name == "Bad Feed"
