"""Tests for research stage."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from src.models import (
    ComparisonItem,
    ComparisonPair,
    GeoReference,
    KeyQuote,
    ResearchBundle,
    SelectedStory,
    Statistic,
    TimelineEvent,
)
from src.research.research import run_research


def _make_bundle() -> ResearchBundle:
    return ResearchBundle(
        story_id="",
        statistics=[
            Statistic(label="NPT Members", value="191 countries", source="UN", context="Nearly universal"),
        ],
        timeline=[
            TimelineEvent(date="Mar 2026", description="Iran begins NPT withdrawal", source="Al Jazeera"),
        ],
        comparisons=[
            ComparisonPair(
                topic="Nuclear Programs",
                side_a=ComparisonItem(label="Iran", value="No weapons", subtitle="Enrichment at 60%"),
                side_b=ComparisonItem(label="North Korea", value="40+ warheads", subtitle="Left NPT in 2003"),
            ),
        ],
        geo_references=[
            GeoReference(region="Iran", relevance="Central to NPT withdrawal"),
        ],
        key_quotes=[
            KeyQuote(text="Why follow rules that don't protect you?", speaker="Iranian hardliners"),
        ],
        additional_context="Iran is the first country since North Korea to threaten NPT withdrawal.",
    )


class TestResearchBundle:
    def test_create(self) -> None:
        bundle = _make_bundle()
        assert len(bundle.statistics) == 1
        assert len(bundle.timeline) == 1
        assert len(bundle.comparisons) == 1
        assert bundle.geo_references[0].region == "Iran"

    def test_frozen(self) -> None:
        bundle = _make_bundle()
        with pytest.raises(Exception):
            bundle.story_id = "changed"  # type: ignore[misc]

    def test_serialization_roundtrip(self) -> None:
        bundle = _make_bundle()
        json_str = bundle.model_dump_json()
        restored = ResearchBundle.model_validate_json(json_str)
        assert len(restored.statistics) == 1
        assert restored.statistics[0].value == "191 countries"

    def test_empty_bundle(self) -> None:
        empty = ResearchBundle(story_id="test")
        assert empty.statistics == []
        assert empty.timeline == []
        assert empty.additional_context == ""


class TestRunResearch:
    @pytest.fixture
    def story_on_disk(self, tmp_path: Path) -> Path:
        story = SelectedStory(
            story_id="test-story", slug="test-story",
            title="Iran NPT Withdrawal", url="https://example.com",
            source_name="Al Jazeera", content="Article content. " * 50,
            angle="Nuclear implications",
        )
        story_dir = tmp_path / "selected" / "test-story"
        story_dir.mkdir(parents=True)
        (story_dir / "story.json").write_text(story.model_dump_json(), encoding="utf-8")
        return tmp_path

    @patch("src.research.research._invoke_claude_with_tools")
    async def test_success(
        self, mock_claude: AsyncMock, story_on_disk: Path
    ) -> None:
        mock_claude.return_value = _make_bundle().model_dump()

        with patch(
            "src.research.research.selected_story_path",
            side_effect=lambda sid, f: story_on_disk / "selected" / sid / f,
        ):
            result = await run_research("run-001", "test-story", "2026-03-29")

        assert result.story_id == "test-story"
        assert len(result.statistics) == 1
        assert (story_on_disk / "selected" / "test-story" / "research.json").exists()

    @patch("src.research.research._invoke_claude_with_tools")
    async def test_failure_returns_empty_bundle(
        self, mock_claude: AsyncMock, story_on_disk: Path
    ) -> None:
        mock_claude.side_effect = Exception("Claude failed")

        with patch(
            "src.research.research.selected_story_path",
            side_effect=lambda sid, f: story_on_disk / "selected" / sid / f,
        ):
            result = await run_research("run-001", "test-story", "2026-03-29")

        assert result.story_id == "test-story"
        assert result.statistics == []  # Empty bundle, not exception
