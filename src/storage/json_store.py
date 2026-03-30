"""JSON file I/O utilities for pipeline stage communication.

Each stage reads from JSON file, writes to JSON file.
Uses model.model_dump_json() for serialization, explicit encoding='utf-8'.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel

from src.config import PROJECT_ROOT

T = TypeVar("T", bound=BaseModel)

DATA_DIR = PROJECT_ROOT / "data"


# --- Path builders ---


def raw_articles_path(date: str, run_id: str) -> Path:
    """Path to raw articles JSON: data/raw/{date}/{run_id}/articles.json"""
    return DATA_DIR / "raw" / date / run_id / "articles.json"


def ranked_path(date: str, run_id: str) -> Path:
    """Path to ranked results JSON: data/ranked/{date}/{run_id}/ranked.json"""
    return DATA_DIR / "ranked" / date / run_id / "ranked.json"


def selected_story_dir(story_id: str) -> Path:
    """Path to selected story directory: data/selected/{story_id}/"""
    return DATA_DIR / "selected" / story_id


def selected_story_path(story_id: str, filename: str = "story.json") -> Path:
    """Path to a file in a selected story directory."""
    return selected_story_dir(story_id) / filename


def run_status_path(run_id: str) -> Path:
    """Path to run status JSON: data/runs/{run_id}/run_status.json"""
    return DATA_DIR / "runs" / run_id / "run_status.json"


def published_path(story_id: str) -> Path:
    """Path to published record: data/published/{story_id}.json"""
    return DATA_DIR / "published" / f"{story_id}.json"


# --- Read / Write ---


def write_json(path: Path, model: BaseModel) -> Path:
    """Write a Pydantic model to a JSON file.

    Uses model.model_dump_json() (not json.dumps(model.model_dump())).
    Creates parent directories if needed.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(model.model_dump_json(indent=2), encoding="utf-8")
    return path


def write_json_list(path: Path, models: list[BaseModel]) -> Path:
    """Write a list of Pydantic models to a JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [json.loads(m.model_dump_json()) for m in models]
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def read_json(path: Path, model_class: type[T]) -> T:
    """Read a JSON file and validate it into a Pydantic model."""
    raw = path.read_text(encoding="utf-8")
    return model_class.model_validate_json(raw)


def read_json_list(path: Path, model_class: type[T]) -> list[T]:
    """Read a JSON file containing a list and validate each item."""
    raw = path.read_text(encoding="utf-8")
    items = json.loads(raw)
    return [model_class.model_validate(item) for item in items]


def ensure_data_dirs() -> None:
    """Create required data directories if they don't exist."""
    for subdir in ("raw", "ranked", "selected", "published", "runs"):
        (DATA_DIR / subdir).mkdir(parents=True, exist_ok=True)
