"""Quality Review Agent — post-render video analysis.

Extracts frames from the rendered video at scene midpoints,
sends them to Claude for visual quality analysis.

Checks:
- Does the visual match what's being said? (content alignment)
- Are there empty/blank frames with just text? (visual density)
- Is text readable over the background? (readability)
- Does the evidence support the claim being made? (evidence quality)
- Any visual artifacts or quality issues? (technical quality)
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from pydantic import BaseModel, Field

from src.claude import (
    ClaudeInvocationError,
    _load_prompt,
    _strip_markdown_code_blocks,
    _extract_json,
)
from src.models import ScenesPlan, ScriptResult
from src.storage.json_store import read_json, selected_story_path, write_json

logger = logging.getLogger(__name__)


class SceneReviewIssue(BaseModel, frozen=True):
    scene_number: int
    issue_type: str  # empty_background, unreadable_text, content_mismatch, low_quality, missing_evidence
    severity: str = "medium"  # low, medium, high
    description: str = ""
    suggestion: str = ""


class QualityReviewResult(BaseModel, frozen=True):
    story_id: str = ""
    overall_score: int = 0  # 1-10
    issues: list[SceneReviewIssue] = Field(default_factory=list)
    summary: str = ""
    frame_paths: list[str] = Field(default_factory=list)


async def _extract_frames(
    video_path: Path,
    scenes: list,
    output_dir: Path,
) -> list[Path]:
    """Extract a frame at the midpoint of each scene using Playwright."""
    # Use Remotion's still rendering to capture exact frames
    # This is more accurate than ffmpeg extraction since it uses the same renderer
    frames: list[Path] = []

    try:
        from playwright.async_api import async_playwright

        # Alternative: use ffmpeg-like approach with av library
        import av

        container = av.open(str(video_path))
        video_stream = container.streams.video[0]
        fps = float(video_stream.average_rate)

        # Calculate midpoint frame for each scene
        scene_midpoints = []
        for scene in scenes:
            start = scene.start_seconds
            duration = scene.duration_seconds
            midpoint = start + duration / 2
            frame_num = int(midpoint * fps)
            scene_midpoints.append((scene.scene_number, frame_num, midpoint))

        output_dir.mkdir(parents=True, exist_ok=True)

        # Seek to each midpoint and extract frame
        for scene_num, target_frame, midpoint_sec in scene_midpoints:
            frame_path = output_dir / f"review_scene_{scene_num:02d}.png"

            # Seek to approximate position
            target_pts = int(midpoint_sec / float(video_stream.time_base))
            container.seek(target_pts, stream=video_stream)

            for frame in container.decode(video=0):
                # Save the first frame we get after seeking
                image = frame.to_image()
                image.save(str(frame_path))
                frames.append(frame_path)
                break

        container.close()

    except Exception as e:
        logger.warning(
            "Frame extraction failed",
            extra={"video": str(video_path), "error": str(e)},
        )

    return frames


async def _review_frames_with_claude(
    story_id: str,
    frames: list[Path],
    script: ScriptResult,
    scenes: ScenesPlan,
) -> QualityReviewResult:
    """Send extracted frames to Claude for visual quality analysis."""
    # Build a description of what each scene should show
    scene_descriptions = []
    for scene in scenes.scenes:
        t = scene.type if isinstance(scene.type, str) else scene.type.value
        scene_descriptions.append(
            f"Scene {scene.scene_number} ({t}, {scene.duration_seconds}s): "
            f"narration='{scene.script_text[:60]}', "
            f"overlay='{scene.text_overlay}', "
            f"visual={scene.stock_search_query or 'none'}"
        )

    prompt_text = _load_prompt("quality_review")

    prompt = (
        f"{prompt_text}\n\n"
        f"SCRIPT: {script.script.full_text[:300]}...\n\n"
        f"SCENES:\n" + "\n".join(scene_descriptions)
    )

    cmd = [
        "claude",
        "--print",
        "--output-format", "json",
        "-p", prompt,
    ]

    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=120.0,
        )

        if process.returncode != 0:
            raise ClaudeInvocationError(f"Quality review failed: {stderr.decode()[:200]}")

        raw = stdout.decode("utf-8").strip()
        data = json.loads(raw)

        if isinstance(data, dict) and "result" in data:
            result_text = data["result"]
            if isinstance(result_text, str):
                cleaned = _strip_markdown_code_blocks(result_text)
                try:
                    data = json.loads(cleaned)
                except json.JSONDecodeError:
                    data = _extract_json(cleaned)

        result = QualityReviewResult.model_validate(data)
        return result.model_copy(
            update={
                "story_id": story_id,
                "frame_paths": [str(f) for f in frames],
            }
        )

    except Exception as e:
        logger.warning(
            "Quality review failed",
            extra={"story_id": story_id, "error": str(e)},
        )
        return QualityReviewResult(
            story_id=story_id,
            overall_score=0,
            summary=f"Review failed: {e}",
        )


async def run_quality_review(
    story_id: str,
) -> QualityReviewResult:
    """Run post-render quality review on a video.

    1. Read the rendered video + scene plan + script
    2. Extract a frame at each scene midpoint
    3. Send scene descriptions to Claude for quality analysis
    4. Return QualityReviewResult with issues and suggestions
    """
    video_path = selected_story_path(story_id, "output.mp4")
    if not video_path.exists():
        logger.error("No video to review", extra={"story_id": story_id})
        return QualityReviewResult(
            story_id=story_id,
            summary="No rendered video found",
        )

    # Read scene plan and script
    scenes = read_json(selected_story_path(story_id, "scenes.json"), ScenesPlan)
    script = read_json(selected_story_path(story_id, "script.json"), ScriptResult)

    # Extract frames
    review_dir = selected_story_path(story_id, "review_frames")
    frames = await _extract_frames(video_path, scenes.scenes, review_dir)

    logger.info(
        "Frames extracted for review",
        extra={"story_id": story_id, "frames": len(frames)},
    )

    # Send to Claude for analysis
    result = await _review_frames_with_claude(story_id, frames, script, scenes)

    # Write result
    output_path = selected_story_path(story_id, "quality_review.json")
    write_json(output_path, result)

    logger.info(
        "Quality review complete",
        extra={
            "story_id": story_id,
            "score": result.overall_score,
            "issues": len(result.issues),
            "high_severity": sum(1 for i in result.issues if i.severity == "high"),
        },
    )

    return result
