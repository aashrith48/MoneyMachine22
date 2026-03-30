"""Tests for fact-checking."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

from src.models import (
    ClaimVerification,
    FactCheckResult,
    FactCheckStatus,
    ReviewStatus,
    Script,
    ScriptBeat,
    ScriptResult,
    SelectedStory,
    Severity,
)
from src.review.fact_check import run_fact_check


class TestRunFactCheck:
    def _setup_story(self, tmp_path: Path) -> Path:
        story = SelectedStory(
            story_id="test-story", slug="test-story",
            title="Test Article", url="https://example.com",
            source_name="BBC", content="Article content here. " * 20,
        )
        script = ScriptResult(
            run_id="r1", story_id="test-story",
            script=Script(
                story_id="test-story", full_text="Test script. Claims here.",
                word_count=148, estimated_duration_seconds=55.0,
                beats=ScriptBeat(hook="Hook.", context="Context.",
                                 explanation="Explanation.", implication="Impact.",
                                 cta="Follow."),
            ),
        )
        story_dir = tmp_path / "selected" / "test-story"
        story_dir.mkdir(parents=True)
        (story_dir / "story.json").write_text(story.model_dump_json(), encoding="utf-8")
        (story_dir / "script.json").write_text(script.model_dump_json(), encoding="utf-8")
        return tmp_path

    @patch("src.review.fact_check.invoke_claude")
    async def test_success(self, mock_claude: AsyncMock, tmp_path: Path) -> None:
        self._setup_story(tmp_path)

        mock_claude.return_value = FactCheckResult(
            story_id="",
            overall_status=ReviewStatus.PASS,
            claims=[
                ClaimVerification(
                    claim="Test claim",
                    status=FactCheckStatus.VERIFIED,
                    severity=Severity.LOW,
                    source_evidence="Source confirms this.",
                ),
            ],
            summary="All claims verified.",
        )

        with patch("src.review.fact_check.selected_story_path",
                    side_effect=lambda sid, f: tmp_path / "selected" / sid / f):
            result = await run_fact_check("test-story")

        assert result.story_id == "test-story"
        assert result.overall_status == ReviewStatus.PASS
        assert len(result.claims) == 1

    @patch("src.review.fact_check.invoke_claude")
    async def test_fail_status(self, mock_claude: AsyncMock, tmp_path: Path) -> None:
        self._setup_story(tmp_path)

        mock_claude.return_value = FactCheckResult(
            story_id="",
            overall_status=ReviewStatus.FAIL,
            claims=[
                ClaimVerification(
                    claim="False claim",
                    status=FactCheckStatus.CONTRADICTED,
                    severity=Severity.HIGH,
                ),
            ],
            summary="Contradicted claim found.",
        )

        with patch("src.review.fact_check.selected_story_path",
                    side_effect=lambda sid, f: tmp_path / "selected" / sid / f):
            result = await run_fact_check("test-story")

        assert result.overall_status == ReviewStatus.FAIL
