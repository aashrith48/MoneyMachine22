"""Tests for story selection and slug generation."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from src.models import RankingResult, ScoredArticle
from src.ranking.selector import generate_slug, select_top_stories, _unique_slug


class TestGenerateSlug:
    def test_basic(self) -> None:
        assert generate_slug("EU Imposes New Sanctions") == "eu-imposes-new-sanctions"

    def test_special_characters(self) -> None:
        slug = generate_slug("What's Next? U.S.-China Trade War!")
        # Apostrophe and periods become hyphens after regex
        assert "next" in slug
        assert "china" in slug
        assert "trade-war" in slug
        assert all(c.isascii() for c in slug)

    def test_unicode_arabic(self) -> None:
        slug = generate_slug("الأخبار العربية - Breaking News")
        assert "breaking-news" in slug
        assert all(c.isascii() for c in slug)

    def test_unicode_accented(self) -> None:
        slug = generate_slug("Café Naïve Résumé")
        assert slug == "cafe-naive-resume"

    def test_truncation(self) -> None:
        long_title = "A " * 50 + "Very Long Title"
        slug = generate_slug(long_title, max_length=30)
        assert len(slug) <= 30

    def test_empty_after_strip(self) -> None:
        assert generate_slug("!@#$%") == "untitled"

    def test_empty_string(self) -> None:
        assert generate_slug("") == "untitled"


class TestUniqueSlug:
    def test_no_conflict(self) -> None:
        assert _unique_slug("test", set()) == "test"

    def test_conflict_appends_suffix(self) -> None:
        assert _unique_slug("test", {"test"}) == "test-2"

    def test_multiple_conflicts(self) -> None:
        assert _unique_slug("test", {"test", "test-2", "test-3"}) == "test-4"


class TestSelectTopStories:
    @pytest.fixture
    def ranking_result(self) -> RankingResult:
        return RankingResult(
            run_id="run-001",
            date="2026-03-28",
            scored_articles=[
                ScoredArticle(
                    id="a1", title="Top Story", url="https://example.com/1",
                    source_name="BBC", novelty_score=9, complexity_score=9,
                    virality_score=9, composite_score=9.0, angle="Top angle",
                ),
                ScoredArticle(
                    id="a2", title="Second Story", url="https://example.com/2",
                    source_name="Reuters", novelty_score=7, complexity_score=8,
                    virality_score=6, composite_score=7.05, angle="Second angle",
                ),
                ScoredArticle(
                    id="a3", title="Skipped Story", url="https://example.com/3",
                    source_name="NPR", novelty_score=5, complexity_score=5,
                    virality_score=5, composite_score=5.0,
                    skip_reason="Too similar to another story",
                ),
            ],
        )

    async def test_selects_top_n(
        self, ranking_result: RankingResult, tmp_path: Path
    ) -> None:
        ranking_path = tmp_path / "ranked.json"
        ranking_path.write_text(
            ranking_result.model_dump_json(), encoding="utf-8"
        )

        with patch("src.ranking.selector.selected_story_dir",
                    side_effect=lambda s: tmp_path / "selected" / s):
            with patch("src.ranking.selector.selected_story_path",
                        side_effect=lambda s, f: tmp_path / "selected" / s / f):
                paths = await select_top_stories(
                    "run-001", "2026-03-28", ranking_path, max_stories=5
                )

        assert len(paths) == 2  # Third has skip_reason

    async def test_skips_articles_with_skip_reason(
        self, ranking_result: RankingResult, tmp_path: Path
    ) -> None:
        ranking_path = tmp_path / "ranked.json"
        ranking_path.write_text(
            ranking_result.model_dump_json(), encoding="utf-8"
        )

        with patch("src.ranking.selector.selected_story_dir",
                    side_effect=lambda s: tmp_path / "selected" / s):
            with patch("src.ranking.selector.selected_story_path",
                        side_effect=lambda s, f: tmp_path / "selected" / s / f):
                paths = await select_top_stories(
                    "run-001", "2026-03-28", ranking_path, max_stories=5
                )

        # Only 2 stories selected (third has skip_reason)
        story_names = [p.name for p in paths]
        assert "skipped-story" not in story_names

    async def test_empty_ranking(self, tmp_path: Path) -> None:
        empty = RankingResult(run_id="r1", date="2026-03-28", scored_articles=[])
        ranking_path = tmp_path / "ranked.json"
        ranking_path.write_text(empty.model_dump_json(), encoding="utf-8")

        paths = await select_top_stories("r1", "2026-03-28", ranking_path)
        assert paths == []
