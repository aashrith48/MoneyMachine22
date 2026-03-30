"""Scene planning via Claude Code.

Maps scripts to visual scenes. Uses ACTUAL audio duration from timestamps
(not estimated) — TTS + whisper must run BEFORE scene planning.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from src.claude import invoke_claude, invoke_claude_list
from src.models import (
    CaptionWord,
    ResearchBundle,
    Scene,
    ScenesPlan,
    ScriptResult,
    VisualEvidenceManifest,
)
from src.storage.json_store import read_json, selected_story_path, write_json

logger = logging.getLogger(__name__)

# Business validation constants
MIN_SCENE_DURATION = 3.0
MAX_CONSECUTIVE_SAME_TYPE = 2


class ScenePlanValidationError(Exception):
    """Raised when scene plan fails business validation."""


def validate_scene_plan(plan: ScenesPlan, audio_duration: float) -> list[str]:
    """Validate scene plan against business rules.

    Returns list of validation errors. Empty = valid.
    """
    errors: list[str] = []

    if not plan.scenes:
        errors.append("Scene plan has no scenes")
        return errors

    # Total duration should match audio
    total = sum(s.duration_seconds for s in plan.scenes)
    if abs(total - audio_duration) > 2.0:
        errors.append(
            f"Total scene duration ({total:.1f}s) doesn't match "
            f"audio duration ({audio_duration:.1f}s)"
        )

    # No scene < 3 seconds
    for scene in plan.scenes:
        if scene.duration_seconds < MIN_SCENE_DURATION:
            errors.append(
                f"Scene {scene.scene_number} is {scene.duration_seconds}s "
                f"(minimum {MIN_SCENE_DURATION}s)"
            )

    # Check for gaps
    for i in range(len(plan.scenes) - 1):
        current_end = plan.scenes[i].start_seconds + plan.scenes[i].duration_seconds
        next_start = plan.scenes[i + 1].start_seconds
        gap = abs(next_start - current_end)
        if gap > 0.5:
            errors.append(
                f"Gap of {gap:.1f}s between scenes {plan.scenes[i].scene_number} "
                f"and {plan.scenes[i + 1].scene_number}"
            )

    # No same type 3x in a row
    for i in range(len(plan.scenes) - 2):
        if (
            plan.scenes[i].type == plan.scenes[i + 1].type
            and plan.scenes[i + 1].type == plan.scenes[i + 2].type
        ):
            errors.append(
                f"Same scene type ({plan.scenes[i].type}) used 3x in a row "
                f"(scenes {plan.scenes[i].scene_number}-{plan.scenes[i + 2].scene_number})"
            )

    # First scene should be TITLE_CARD or KINETIC_TEXT
    first_type = plan.scenes[0].type
    if first_type not in ("TITLE_CARD", "KINETIC_TEXT"):
        errors.append(
            f"First scene should be TITLE_CARD or KINETIC_TEXT, got {first_type}"
        )

    return errors


def _get_audio_duration(timestamps_path: Path) -> float:
    """Get audio duration from timestamps file."""
    raw = timestamps_path.read_text(encoding="utf-8")
    words = [CaptionWord.model_validate(w) for w in json.loads(raw)]

    if not words:
        return 60.0  # Default fallback

    return words[-1].end_ms / 1000.0


async def run_scene_planning(
    run_id: str,
    story_id: str,
    research: ResearchBundle | None = None,
    evidence: VisualEvidenceManifest | None = None,
) -> Path:
    """Generate a scene plan for a story.

    Reads script.json AND timestamps.json (from TTS stage).
    Uses ACTUAL audio duration for scene timing.
    Optionally uses ResearchBundle for real data in charts/timelines/comparisons.
    """
    # Read script
    script_path = selected_story_path(story_id, "script.json")
    script_result = read_json(script_path, ScriptResult)
    script = script_result.script

    # Get actual audio duration from timestamps
    timestamps_path = selected_story_path(story_id, "timestamps.json")
    if timestamps_path.exists():
        audio_duration = _get_audio_duration(timestamps_path)
    else:
        audio_duration = script.estimated_duration_seconds
        logger.warning(
            "Timestamps not found, using estimated duration",
            extra={"story_id": story_id, "duration": audio_duration},
        )

    # Prepare input for Claude
    input_data = (
        f"Script:\n{script.full_text}\n\n"
        f"Audio duration: {audio_duration:.1f} seconds\n"
        f"Key terms: {', '.join(script.key_terms)}\n\n"
        f"Beat structure:\n"
        f"  Hook (0-5s): {script.beats.hook}\n"
        f"  Context (5-15s): {script.beats.context}\n"
        f"  Explanation (15-40s): {script.beats.explanation}\n"
        f"  Implication (40-55s): {script.beats.implication}\n"
        f"  CTA (55-60s): {script.beats.cta}\n"
    )

    # Inject research data for richer scene visuals
    if research:
        import json as _json

        input_data += "\nRESEARCH DATA (use for scene data_points — do NOT invent data):\n"
        if research.statistics:
            input_data += f"Statistics: {_json.dumps([s.model_dump() for s in research.statistics])}\n"
        if research.timeline:
            input_data += f"Timeline: {_json.dumps([t.model_dump() for t in research.timeline])}\n"
        if research.comparisons:
            input_data += f"Comparisons: {_json.dumps([c.model_dump() for c in research.comparisons])}\n"
        if research.geo_references:
            input_data += f"Geographic regions: {_json.dumps([g.model_dump() for g in research.geo_references])}\n"
        if research.key_quotes:
            input_data += f"Key quotes: {_json.dumps([q.model_dump() for q in research.key_quotes])}\n"

    # Inject visual evidence manifest so scene planner uses real screenshots/photos
    if evidence and evidence.evidence:
        import json as _json2

        input_data += "\nAVAILABLE VISUAL EVIDENCE (use these as scene backgrounds — reference by evidence_id):\n"
        for ev in evidence.evidence:
            input_data += (
                f"  - evidence_id: \"{ev.evidence_id}\", type: {ev.evidence_type}, "
                f"description: \"{ev.description[:80]}\", "
                f"relevance: \"{ev.relevance}\"\n"
            )
        input_data += (
            "\nIMPORTANT: For each scene, set stock_search_query to the evidence_id of the "
            "visual evidence that should be used as the background for that scene. "
            "Every scene MUST have a visual background — use evidence screenshots, charts, "
            "maps, or photos. Do NOT leave any scene without a visual. "
            "If no evidence fits a scene, set stock_search_query to a Pexels search query.\n"
        )

    # Invoke Claude — returns JSON array of scenes
    scenes = await invoke_claude_list(
        "scene_planning",
        input_data,
        Scene,
        timeout=120,
        model="sonnet",
    )

    # Wrap in ScenesPlan with pipeline metadata
    plan = ScenesPlan(
        run_id=run_id,
        story_id=story_id,
        total_duration_seconds=audio_duration,
        scenes=scenes,
    )

    # Business validation
    validation_errors = validate_scene_plan(plan, audio_duration)
    if validation_errors:
        logger.warning(
            "Scene plan has validation issues",
            extra={
                "story_id": story_id,
                "errors": validation_errors,
            },
        )
        # Retry once
        feedback_input = (
            input_data
            + "\n\nThe previous scene plan had these issues:\n"
            + "\n".join(f"- {e}" for e in validation_errors)
            + "\n\nPlease fix these issues."
        )

        scenes = await invoke_claude_list(
            "scene_planning",
            feedback_input,
            Scene,
            timeout=120,
        model="sonnet",
        )
        plan = ScenesPlan(
            run_id=run_id,
            story_id=story_id,
            total_duration_seconds=audio_duration,
            scenes=scenes,
        )

    # Write output
    output_path = selected_story_path(story_id, "scenes.json")
    write_json(output_path, plan)

    logger.info(
        "Scene planning complete",
        extra={
            "story_id": story_id,
            "scenes": len(plan.scenes),
            "duration": plan.total_duration_seconds,
        },
    )

    return output_path
