"""Python to TypeScript JSON serialization boundary.

Converts snake_case Pydantic model output to camelCase for Remotion consumption.
Without this, Remotion renders with empty fields — a silent bug.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from src.models import CaptionWord, Scene


def snake_to_camel(name: str) -> str:
    """Convert snake_case to camelCase."""
    components = name.split("_")
    return components[0] + "".join(x.title() for x in components[1:])


def convert_keys_to_camel(data: dict | list) -> dict | list:
    """Recursively convert all dict keys from snake_case to camelCase."""
    if isinstance(data, dict):
        return {
            snake_to_camel(k): convert_keys_to_camel(v) for k, v in data.items()
        }
    if isinstance(data, list):
        return [convert_keys_to_camel(item) for item in data]
    return data


def serialize_scenes_for_remotion(
    scenes: list[Scene],
    output_path: Path,
) -> Path:
    """Serialize scene plan to camelCase JSON for Remotion."""
    data = [json.loads(s.model_dump_json()) for s in scenes]
    camel_data = convert_keys_to_camel(data)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(camel_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path


def serialize_captions_for_remotion(
    captions: list[CaptionWord],
    output_path: Path,
) -> Path:
    """Serialize caption timestamps to camelCase JSON for Remotion."""
    data = [json.loads(c.model_dump_json()) for c in captions]
    camel_data = convert_keys_to_camel(data)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(camel_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path


def serialize_video_input(
    scenes: list[Scene],
    captions: list[CaptionWord],
    voiceover_path: str,
    accent_color: str,
    output_path: Path,
    background_music_path: str = "",
) -> Path:
    """Serialize complete video input props for Remotion."""
    data = {
        "scenes": [json.loads(s.model_dump_json()) for s in scenes],
        "captions": [json.loads(c.model_dump_json()) for c in captions],
        "voiceover_path": voiceover_path,
        "background_music_path": background_music_path,
        "accent_color": accent_color,
    }
    camel_data = convert_keys_to_camel(data)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(camel_data, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path
