"""Fact-checking via Claude Code.

Verifies claims in generated scripts against source articles.
Conservative approach: flag uncertain claims as "unverified" not "verified".
"""

from __future__ import annotations

import logging
from pathlib import Path

from src.claude import invoke_claude
from src.models import (
    FactCheckResult,
    ReviewStatus,
    ScriptResult,
    SelectedStory,
)
from src.storage.json_store import read_json, selected_story_path, write_json

logger = logging.getLogger(__name__)


async def run_fact_check(
    story_id: str,
) -> FactCheckResult:
    """Fact-check a generated script against its source article.

    Returns FactCheckResult with overall status (pass/fail/warn) and claim details.
    """
    # Read script and source story
    script_result = read_json(
        selected_story_path(story_id, "script.json"), ScriptResult
    )
    story = read_json(
        selected_story_path(story_id, "story.json"), SelectedStory
    )

    script = script_result.script

    input_data = (
        f"SCRIPT TO FACT-CHECK:\n{script.full_text}\n\n"
        f"SOURCE ARTICLE:\n"
        f"Title: {story.title}\n"
        f"Source: {story.source_name}\n"
        f"URL: {story.url}\n"
        f"Content:\n{story.content}\n"
    )

    result = await invoke_claude(
        "fact_check",
        input_data,
        FactCheckResult,
        timeout=120,
        model="opus",
    )

    # Ensure story_id is set
    result = result.model_copy(update={"story_id": story_id})

    # Write to review output
    output_path = selected_story_path(story_id, "fact_check.json")
    write_json(output_path, result)

    logger.info(
        "Fact-check complete",
        extra={
            "story_id": story_id,
            "overall_status": result.overall_status,
            "claims_checked": len(result.claims),
            "verified": sum(1 for c in result.claims if c.status.value == "verified"),
            "unverified": sum(1 for c in result.claims if c.status.value == "unverified"),
            "contradicted": sum(1 for c in result.claims if c.status.value == "contradicted"),
        },
    )

    return result
