"""Bias detection via Claude Code.

Analyzes scripts for loaded language, framing bias, omission, false equivalence,
and source imbalance. Reads script ONLY (not sources) to avoid anchoring bias.
"""

from __future__ import annotations

import logging
from pathlib import Path

from src.claude import invoke_claude
from src.models import BiasResult, ScriptResult
from src.storage.json_store import read_json, selected_story_path, write_json

logger = logging.getLogger(__name__)


async def run_bias_detection(
    story_id: str,
) -> BiasResult:
    """Analyze a script for bias.

    Reads script only — not source articles — to avoid anchoring.
    Returns BiasResult with score (1-10) and flagged items.
    Bias score 7+ requires significant rewrite.
    """
    script_result = read_json(
        selected_story_path(story_id, "script.json"), ScriptResult
    )
    script = script_result.script

    # Script only — no source content (to avoid anchoring bias)
    input_data = (
        f"SCRIPT TO ANALYZE FOR BIAS:\n\n{script.full_text}\n\n"
        f"Beat breakdown:\n"
        f"  Hook: {script.beats.hook}\n"
        f"  Context: {script.beats.context}\n"
        f"  Explanation: {script.beats.explanation}\n"
        f"  Implication: {script.beats.implication}\n"
        f"  CTA: {script.beats.cta}\n"
    )

    result = await invoke_claude(
        "bias_detection",
        input_data,
        BiasResult,
        timeout=120,
        model="opus",
    )

    # Ensure story_id is set
    result = result.model_copy(update={"story_id": story_id})

    # Write output
    output_path = selected_story_path(story_id, "bias_detection.json")
    write_json(output_path, result)

    logger.info(
        "Bias detection complete",
        extra={
            "story_id": story_id,
            "bias_score": result.bias_score,
            "issues_found": len(result.flagged_items),
            "missing_perspectives": len(result.missing_perspectives),
        },
    )

    return result
