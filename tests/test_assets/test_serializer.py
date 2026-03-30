"""Tests for Python→TypeScript JSON serialization."""

from __future__ import annotations

import json
from pathlib import Path

from src.assets.serializer import (
    convert_keys_to_camel,
    serialize_captions_for_remotion,
    serialize_scenes_for_remotion,
    serialize_video_input,
    snake_to_camel,
)
from src.models import CaptionWord, Scene, SceneType


class TestSnakeToCamel:
    def test_basic(self) -> None:
        assert snake_to_camel("start_seconds") == "startSeconds"

    def test_single_word(self) -> None:
        assert snake_to_camel("type") == "type"

    def test_multiple_underscores(self) -> None:
        assert snake_to_camel("stock_search_query") == "stockSearchQuery"

    def test_already_camel(self) -> None:
        assert snake_to_camel("startSeconds") == "startSeconds"


class TestConvertKeysToCamel:
    def test_flat_dict(self) -> None:
        result = convert_keys_to_camel({"start_seconds": 5, "scene_number": 1})
        assert result == {"startSeconds": 5, "sceneNumber": 1}

    def test_nested_dict(self) -> None:
        result = convert_keys_to_camel({
            "data_points": {"min_value": 0, "max_value": 100}
        })
        assert result == {"dataPoints": {"minValue": 0, "maxValue": 100}}

    def test_list_of_dicts(self) -> None:
        result = convert_keys_to_camel([
            {"scene_number": 1},
            {"scene_number": 2},
        ])
        assert result == [{"sceneNumber": 1}, {"sceneNumber": 2}]

    def test_primitive_passthrough(self) -> None:
        assert convert_keys_to_camel("hello") == "hello"
        assert convert_keys_to_camel(42) == 42


class TestSerializeScenesForRemotion:
    def test_writes_camel_case_json(self, tmp_path: Path) -> None:
        scenes = [
            Scene(
                scene_number=1,
                type=SceneType.TITLE_CARD,
                start_seconds=0,
                duration_seconds=5,
                script_text="Hook text",
                text_overlay="BREAKING NEWS",
                visual_description="News graphic",
                transition_type="fade",
            ),
        ]

        output = tmp_path / "scenes.json"
        serialize_scenes_for_remotion(scenes, output)

        data = json.loads(output.read_text(encoding="utf-8"))
        assert isinstance(data, list)
        assert data[0]["sceneNumber"] == 1
        assert data[0]["startSeconds"] == 0
        assert data[0]["durationSeconds"] == 5
        assert data[0]["scriptText"] == "Hook text"
        # Verify no snake_case keys remain
        assert "scene_number" not in data[0]
        assert "start_seconds" not in data[0]


class TestSerializeCaptionsForRemotion:
    def test_writes_camel_case(self, tmp_path: Path) -> None:
        captions = [
            CaptionWord(text="The", start_ms=0, end_ms=200),
            CaptionWord(text=" EU", start_ms=200, end_ms=400),
        ]

        output = tmp_path / "captions.json"
        serialize_captions_for_remotion(captions, output)

        data = json.loads(output.read_text(encoding="utf-8"))
        assert data[0]["startMs"] == 0
        assert data[1]["text"] == " EU"
        assert "start_ms" not in data[0]


class TestSerializeVideoInput:
    def test_complete_output(self, tmp_path: Path) -> None:
        scenes = [
            Scene(
                scene_number=1,
                type=SceneType.KINETIC_TEXT,
                start_seconds=0,
                duration_seconds=10,
                script_text="Test",
                text_overlay="",
                visual_description="",
                transition_type="fade",
            ),
        ]
        captions = [CaptionWord(text="Test", start_ms=0, end_ms=500)]

        output = tmp_path / "input.json"
        serialize_video_input(
            scenes, captions, "voiceover.mp3", "#3B82F6", output
        )

        data = json.loads(output.read_text(encoding="utf-8"))
        assert "scenes" in data
        assert "captions" in data
        assert data["voiceoverPath"] == "voiceover.mp3"
        assert data["accentColor"] == "#3B82F6"
