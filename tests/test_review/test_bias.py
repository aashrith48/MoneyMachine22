"""Tests for bias detection."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

from src.models import (
    BiasIssue,
    BiasResult,
    Script,
    ScriptBeat,
    ScriptResult,
    Severity,
)
from src.review.bias_detection import run_bias_detection


class TestRunBiasDetection:
    def _setup_story(self, tmp_path: Path) -> Path:
        script = ScriptResult(
            run_id="r1", story_id="test-story",
            script=Script(
                story_id="test-story", full_text="Balanced test script.",
                word_count=148, estimated_duration_seconds=55.0,
                beats=ScriptBeat(hook="Hook.", context="Context.",
                                 explanation="Explanation.", implication="Impact.",
                                 cta="Follow."),
            ),
        )
        story_dir = tmp_path / "selected" / "test-story"
        story_dir.mkdir(parents=True)
        (story_dir / "script.json").write_text(script.model_dump_json(), encoding="utf-8")
        return tmp_path

    @patch("src.review.bias_detection.invoke_claude")
    async def test_low_bias(self, mock_claude: AsyncMock, tmp_path: Path) -> None:
        self._setup_story(tmp_path)

        mock_claude.return_value = BiasResult(
            story_id="",
            bias_score=2,
            flagged_items=[],
            missing_perspectives=[],
            summary="Well balanced script.",
        )

        with patch("src.review.bias_detection.selected_story_path",
                    side_effect=lambda sid, f: tmp_path / "selected" / sid / f):
            result = await run_bias_detection("test-story")

        assert result.story_id == "test-story"
        assert result.bias_score == 2
        assert len(result.flagged_items) == 0

    @patch("src.review.bias_detection.invoke_claude")
    async def test_high_bias(self, mock_claude: AsyncMock, tmp_path: Path) -> None:
        self._setup_story(tmp_path)

        mock_claude.return_value = BiasResult(
            story_id="",
            bias_score=8,
            flagged_items=[
                BiasIssue(
                    issue_type="loaded_language",
                    description="Uses 'regime' instead of 'government'",
                    severity=Severity.HIGH,
                    suggestion="Replace 'regime' with 'government'",
                ),
            ],
            missing_perspectives=["Opposition viewpoint"],
            summary="Significant bias detected.",
        )

        with patch("src.review.bias_detection.selected_story_path",
                    side_effect=lambda sid, f: tmp_path / "selected" / sid / f):
            result = await run_bias_detection("test-story")

        assert result.bias_score == 8
        assert len(result.flagged_items) == 1
