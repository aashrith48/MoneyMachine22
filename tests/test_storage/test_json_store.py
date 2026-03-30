"""Tests for JSON storage utilities."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from src.models import IngestionResult, IngestionStats, RawArticle
from src.storage.json_store import (
    ranked_path,
    raw_articles_path,
    read_json,
    read_json_list,
    run_status_path,
    selected_story_path,
    write_json,
    write_json_list,
)


class TestPathBuilders:
    def test_raw_articles_path(self) -> None:
        path = raw_articles_path("2026-03-28", "run-001")
        assert path.parts[-4:] == ("raw", "2026-03-28", "run-001", "articles.json")

    def test_ranked_path(self) -> None:
        path = ranked_path("2026-03-28", "run-001")
        assert path.parts[-4:] == ("ranked", "2026-03-28", "run-001", "ranked.json")

    def test_selected_story_path(self) -> None:
        path = selected_story_path("eu-sanctions", "script.json")
        assert path.parts[-3:] == ("selected", "eu-sanctions", "script.json")

    def test_run_status_path(self) -> None:
        path = run_status_path("run-001")
        assert path.parts[-3:] == ("runs", "run-001", "run_status.json")


class TestWriteReadJson:
    def test_roundtrip_single_model(
        self, tmp_path: Path, sample_raw_article: RawArticle
    ) -> None:
        file_path = tmp_path / "test.json"
        write_json(file_path, sample_raw_article)

        assert file_path.exists()
        restored = read_json(file_path, RawArticle)
        assert restored.id == sample_raw_article.id
        assert restored.title == sample_raw_article.title

    def test_roundtrip_complex_model(
        self, tmp_path: Path, sample_ingestion_result: IngestionResult
    ) -> None:
        file_path = tmp_path / "ingestion.json"
        write_json(file_path, sample_ingestion_result)

        restored = read_json(file_path, IngestionResult)
        assert len(restored.articles) == 3
        assert restored.stats.total_fetched == 10

    def test_creates_parent_dirs(self, tmp_path: Path) -> None:
        file_path = tmp_path / "nested" / "deep" / "test.json"
        article = RawArticle(id="x", title="x", url="x", source_name="x")
        write_json(file_path, article)
        assert file_path.exists()

    def test_utf8_encoding(self, tmp_path: Path) -> None:
        """Non-ASCII characters (Arabic, accented) are preserved."""
        article = RawArticle(
            id="unicode-test",
            title="Al Jazeera: \u0627\u0644\u0639\u0631\u0628\u064a\u0629 - Caf\u00e9 na\u00efve",
            url="https://example.com",
            source_name="Al Jazeera",
        )
        file_path = tmp_path / "unicode.json"
        write_json(file_path, article)

        restored = read_json(file_path, RawArticle)
        assert "\u0627\u0644\u0639\u0631\u0628\u064a\u0629" in restored.title
        assert "Caf\u00e9" in restored.title

    def test_read_missing_file_raises(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            read_json(tmp_path / "nonexistent.json", RawArticle)


class TestWriteReadJsonList:
    def test_roundtrip_list(
        self, tmp_path: Path, sample_raw_articles: list[RawArticle]
    ) -> None:
        file_path = tmp_path / "articles.json"
        write_json_list(file_path, sample_raw_articles)

        restored = read_json_list(file_path, RawArticle)
        assert len(restored) == 3
        assert restored[0].id == "art-001"
        assert restored[2].id == "art-003"

    def test_empty_list(self, tmp_path: Path) -> None:
        file_path = tmp_path / "empty.json"
        write_json_list(file_path, [])

        restored = read_json_list(file_path, RawArticle)
        assert restored == []
