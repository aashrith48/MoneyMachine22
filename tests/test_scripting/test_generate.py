"""Tests for script generation."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from src.models import Script, ScriptBeat, SelectedStory
from src.scripting.generate import (
    ClaudeScriptResponse,
    ScriptValidationError,
    run_scripting,
    validate_script,
)


def _make_script(
    word_count: int = 148,
    duration: float = 54.8,
    hook: str = "The EU just dropped sanctions.",
    context: str = "For months, tensions have risen.",
    explanation: str = "The new measures target energy exports directly. " * 3,
    implication: str = "Gas prices are climbing.",
    cta: str = "Follow for more.",
) -> Script:
    return Script(
        story_id="test-story",
        full_text=f"{hook} {context} {explanation} {implication} {cta}",
        word_count=word_count,
        estimated_duration_seconds=duration,
        key_terms=["sanctions", "energy"],
        sources_used=["https://example.com"],
        beats=ScriptBeat(
            hook=hook,
            context=context,
            explanation=explanation,
            implication=implication,
            cta=cta,
        ),
    )


class TestValidateScript:
    def test_valid_script(self) -> None:
        errors = validate_script(_make_script())
        assert errors == []

    def test_word_count_too_low(self) -> None:
        errors = validate_script(_make_script(word_count=100))
        assert any("below minimum" in e for e in errors)

    def test_word_count_too_high(self) -> None:
        errors = validate_script(_make_script(word_count=200))
        assert any("above maximum" in e for e in errors)

    def test_missing_beat(self) -> None:
        errors = validate_script(_make_script(hook=""))
        assert any("hook" in e for e in errors)

    def test_missing_multiple_beats(self) -> None:
        errors = validate_script(_make_script(hook="", cta=""))
        assert len([e for e in errors if "Missing beat" in e]) == 2

    def test_duration_too_short(self) -> None:
        errors = validate_script(_make_script(duration=30.0))
        assert any("below minimum" in e for e in errors)

    def test_duration_too_long(self) -> None:
        errors = validate_script(_make_script(duration=80.0))
        assert any("above maximum" in e for e in errors)


def _make_claude_response(
    word_count: int = 148,
    duration: float = 54.8,
    hook: str = "The EU just dropped sanctions.",
    context: str = "For months, tensions have risen.",
    explanation: str = "The new measures target energy exports directly. " * 3,
    implication: str = "Gas prices are climbing.",
    cta: str = "Follow for more.",
) -> ClaudeScriptResponse:
    """Create a ClaudeScriptResponse matching what Claude actually returns."""
    return ClaudeScriptResponse(
        hook=hook,
        context=context,
        explanation=explanation,
        implication=implication,
        cta=cta,
        full_text=f"{hook} {context} {explanation} {implication} {cta}",
        word_count=word_count,
        estimated_duration_seconds=duration,
        key_terms=["sanctions", "energy"],
        sources_used=["https://example.com"],
    )


class TestRunScripting:
    @pytest.fixture
    def story_on_disk(self, tmp_path: Path) -> Path:
        story = SelectedStory(
            story_id="eu-sanctions",
            slug="eu-sanctions",
            title="EU Sanctions Update",
            url="https://example.com",
            source_name="BBC",
            content="Long article content. " * 20,
            angle="Energy impact analysis",
        )
        story_path = tmp_path / "selected" / "eu-sanctions" / "story.json"
        story_path.parent.mkdir(parents=True)
        story_path.write_text(story.model_dump_json(), encoding="utf-8")
        return tmp_path

    @patch("src.scripting.generate.invoke_claude")
    async def test_success(
        self, mock_claude: AsyncMock, story_on_disk: Path
    ) -> None:
        mock_claude.return_value = _make_claude_response()

        with patch(
            "src.scripting.generate.selected_story_path",
            side_effect=lambda sid, f: story_on_disk / "selected" / sid / f,
        ):
            result_path = await run_scripting("run-001", "eu-sanctions")

        assert result_path.exists()
        mock_claude.assert_called_once()

    @patch("src.scripting.generate.invoke_claude")
    async def test_validation_failure_retries(
        self, mock_claude: AsyncMock, story_on_disk: Path
    ) -> None:
        bad_resp = _make_claude_response(word_count=50)
        good_resp = _make_claude_response(word_count=148)
        mock_claude.side_effect = [bad_resp, good_resp]

        with patch(
            "src.scripting.generate.selected_story_path",
            side_effect=lambda sid, f: story_on_disk / "selected" / sid / f,
        ):
            result_path = await run_scripting("run-001", "eu-sanctions")

        assert result_path.exists()
        assert mock_claude.call_count == 2

    @patch("src.scripting.generate.invoke_claude")
    async def test_both_attempts_fail_still_saves(
        self, mock_claude: AsyncMock, story_on_disk: Path
    ) -> None:
        bad_resp = _make_claude_response(word_count=50)
        mock_claude.return_value = bad_resp

        with patch(
            "src.scripting.generate.selected_story_path",
            side_effect=lambda sid, f: story_on_disk / "selected" / sid / f,
        ):
            result_path = await run_scripting("run-001", "eu-sanctions")

        assert result_path.exists()
