"""Tests for scene planning."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from src.models import (
    Scene,
    SceneType,
    ScenesPlan,
    Script,
    ScriptBeat,
    ScriptResult,
)
from src.scene_planning.plan import run_scene_planning, validate_scene_plan


def _make_plan(
    scenes: list[Scene] | None = None,
    total_duration: float = 55.0,
) -> ScenesPlan:
    if scenes is None:
        scenes = [
            Scene(
                scene_number=1,
                type=SceneType.TITLE_CARD,
                start_seconds=0,
                duration_seconds=5,
                script_text="Hook",
                transition_type="fade",
            ),
            Scene(
                scene_number=2,
                type=SceneType.KINETIC_TEXT,
                start_seconds=5,
                duration_seconds=25,
                script_text="Explanation",
                transition_type="fade",
            ),
            Scene(
                scene_number=3,
                type=SceneType.MAP_HIGHLIGHT,
                start_seconds=30,
                duration_seconds=25,
                script_text="Implication",
                transition_type="fade",
            ),
        ]
    return ScenesPlan(
        run_id="run-001",
        story_id="test-story",
        total_duration_seconds=total_duration,
        scenes=scenes,
    )


class TestValidateScenePlan:
    def test_valid_plan(self) -> None:
        plan = _make_plan()
        errors = validate_scene_plan(plan, audio_duration=55.0)
        assert errors == []

    def test_duration_mismatch(self) -> None:
        plan = _make_plan(total_duration=55.0)
        errors = validate_scene_plan(plan, audio_duration=70.0)
        assert any("doesn't match" in e for e in errors)

    def test_scene_too_short(self) -> None:
        plan = _make_plan(
            scenes=[
                Scene(
                    scene_number=1,
                    type=SceneType.TITLE_CARD,
                    start_seconds=0,
                    duration_seconds=2,  # Below 3s minimum
                    script_text="Too short",
                    transition_type="fade",
                ),
            ]
        )
        errors = validate_scene_plan(plan, audio_duration=2.0)
        assert any("minimum" in e for e in errors)

    def test_gap_between_scenes(self) -> None:
        plan = _make_plan(
            scenes=[
                Scene(
                    scene_number=1,
                    type=SceneType.TITLE_CARD,
                    start_seconds=0,
                    duration_seconds=10,
                    script_text="A",
                    transition_type="fade",
                ),
                Scene(
                    scene_number=2,
                    type=SceneType.KINETIC_TEXT,
                    start_seconds=15,  # Gap of 5s
                    duration_seconds=10,
                    script_text="B",
                    transition_type="fade",
                ),
            ]
        )
        errors = validate_scene_plan(plan, audio_duration=25.0)
        assert any("Gap" in e for e in errors)

    def test_same_type_3x(self) -> None:
        plan = _make_plan(
            scenes=[
                Scene(scene_number=1, type=SceneType.KINETIC_TEXT, start_seconds=0,
                      duration_seconds=5, script_text="A", transition_type="fade"),
                Scene(scene_number=2, type=SceneType.KINETIC_TEXT, start_seconds=5,
                      duration_seconds=5, script_text="B", transition_type="fade"),
                Scene(scene_number=3, type=SceneType.KINETIC_TEXT, start_seconds=10,
                      duration_seconds=5, script_text="C", transition_type="fade"),
            ]
        )
        errors = validate_scene_plan(plan, audio_duration=15.0)
        assert any("3x in a row" in e for e in errors)

    def test_first_scene_wrong_type(self) -> None:
        plan = _make_plan(
            scenes=[
                Scene(scene_number=1, type=SceneType.MAP_HIGHLIGHT, start_seconds=0,
                      duration_seconds=10, script_text="A", transition_type="fade"),
            ]
        )
        errors = validate_scene_plan(plan, audio_duration=10.0)
        assert any("TITLE_CARD or KINETIC_TEXT" in e for e in errors)

    def test_empty_scenes(self) -> None:
        plan = _make_plan(scenes=[])
        errors = validate_scene_plan(plan, audio_duration=60.0)
        assert any("no scenes" in e for e in errors)


class TestRunScenePlanning:
    @pytest.fixture
    def story_on_disk(self, tmp_path: Path) -> Path:
        """Set up story directory with script and timestamps."""
        story_dir = tmp_path / "selected" / "test-story"
        story_dir.mkdir(parents=True)

        # Write script.json
        script = ScriptResult(
            run_id="run-001",
            story_id="test-story",
            script=Script(
                story_id="test-story",
                full_text="Hook. Context. Explanation. Implication. CTA.",
                word_count=148,
                estimated_duration_seconds=55.0,
                key_terms=["sanctions", "energy"],
                sources_used=["https://example.com"],
                beats=ScriptBeat(
                    hook="Hook.", context="Context.",
                    explanation="Explanation.", implication="Implication.",
                    cta="CTA.",
                ),
            ),
        )
        (story_dir / "script.json").write_text(
            script.model_dump_json(), encoding="utf-8"
        )

        # Write timestamps.json
        import json
        timestamps = [
            {"text": "Hook", "start_ms": 0, "end_ms": 500},
            {"text": " context", "start_ms": 500, "end_ms": 55000},
        ]
        (story_dir / "timestamps.json").write_text(
            json.dumps(timestamps), encoding="utf-8"
        )

        return tmp_path

    @patch("src.scene_planning.plan.invoke_claude_list")
    async def test_success(
        self, mock_claude: AsyncMock, story_on_disk: Path
    ) -> None:
        mock_claude.return_value = _make_plan().scenes

        with patch(
            "src.scene_planning.plan.selected_story_path",
            side_effect=lambda sid, f: story_on_disk / "selected" / sid / f,
        ):
            result_path = await run_scene_planning("run-001", "test-story")

        assert result_path.exists()
        mock_claude.assert_called_once()

    @patch("src.scene_planning.plan.invoke_claude_list")
    async def test_validation_failure_retries(
        self, mock_claude: AsyncMock, story_on_disk: Path
    ) -> None:
        # First call returns plan with gap, second call returns valid plan
        bad_plan = _make_plan(
            scenes=[
                Scene(scene_number=1, type=SceneType.TITLE_CARD, start_seconds=0,
                      duration_seconds=10, script_text="A", transition_type="fade"),
                Scene(scene_number=2, type=SceneType.KINETIC_TEXT, start_seconds=20,
                      duration_seconds=35, script_text="B", transition_type="fade"),
            ]
        )
        good_plan = _make_plan()
        mock_claude.side_effect = [bad_plan.scenes, good_plan.scenes]

        with patch(
            "src.scene_planning.plan.selected_story_path",
            side_effect=lambda sid, f: story_on_disk / "selected" / sid / f,
        ):
            result_path = await run_scene_planning("run-001", "test-story")

        assert result_path.exists()
        assert mock_claude.call_count == 2
