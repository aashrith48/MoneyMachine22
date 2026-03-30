"""Script generation via Claude Code.

Generates beat-structured voiceover scripts from selected stories.
Includes post-Pydantic business validation (word count, beat completeness).
"""

from __future__ import annotations

import logging
from pathlib import Path

from pydantic import BaseModel, Field

from src.claude import ClaudeInvocationError, ClaudeValidationError, invoke_claude
from src.models import ResearchBundle, Script, ScriptBeat, ScriptResult, SelectedStory
from src.storage.json_store import read_json, selected_story_path, write_json

logger = logging.getLogger(__name__)

# Business validation constants
MIN_WORD_COUNT = 130
MAX_WORD_COUNT = 160
MIN_DURATION = 45.0
MAX_DURATION = 65.0


class ClaudeScriptResponse(BaseModel, frozen=True):
    """Matches the flat JSON structure Claude returns from the scripting prompt."""

    hook: str = ""
    context: str = ""
    explanation: str = ""
    implication: str = ""
    cta: str = ""
    full_text: str = ""
    word_count: int = 0
    estimated_duration_seconds: float = 0.0
    key_terms: list[str] = Field(default_factory=list)
    sources_used: list[str] = Field(default_factory=list)


def _response_to_script(resp: ClaudeScriptResponse, story_id: str) -> Script:
    """Convert Claude's flat response into our nested Script model."""
    return Script(
        story_id=story_id,
        full_text=resp.full_text,
        word_count=resp.word_count,
        estimated_duration_seconds=resp.estimated_duration_seconds,
        key_terms=resp.key_terms,
        sources_used=resp.sources_used,
        beats=ScriptBeat(
            hook=resp.hook,
            context=resp.context,
            explanation=resp.explanation,
            implication=resp.implication,
            cta=resp.cta,
        ),
    )


class ScriptValidationError(Exception):
    """Raised when script fails business validation."""


def validate_script(script: Script) -> list[str]:
    """Validate script against business rules.

    Returns list of validation errors. Empty list = valid.
    """
    errors: list[str] = []

    # Word count check
    if script.word_count < MIN_WORD_COUNT:
        errors.append(f"Word count {script.word_count} below minimum {MIN_WORD_COUNT}")
    if script.word_count > MAX_WORD_COUNT:
        errors.append(f"Word count {script.word_count} above maximum {MAX_WORD_COUNT}")

    # Beat completeness
    beats = script.beats
    if not beats.hook:
        errors.append("Missing beat: hook")
    if not beats.context:
        errors.append("Missing beat: context")
    if not beats.explanation:
        errors.append("Missing beat: explanation")
    if not beats.implication:
        errors.append("Missing beat: implication")
    if not beats.cta:
        errors.append("Missing beat: cta")

    # Duration check
    if script.estimated_duration_seconds < MIN_DURATION:
        errors.append(
            f"Duration {script.estimated_duration_seconds}s below minimum {MIN_DURATION}s"
        )
    if script.estimated_duration_seconds > MAX_DURATION:
        errors.append(
            f"Duration {script.estimated_duration_seconds}s above maximum {MAX_DURATION}s"
        )

    return errors


async def _invoke_scripting(input_data: str, story_id: str) -> Script:
    """Invoke Claude and convert response to Script model."""
    resp = await invoke_claude(
        "scripting",
        input_data,
        ClaudeScriptResponse,
        timeout=120,
        model="opus",
    )
    return _response_to_script(resp, story_id)


async def run_scripting(
    run_id: str,
    story_id: str,
    research: ResearchBundle | None = None,
    rewrite_feedback: str | None = None,
) -> Path:
    """Generate a script for a selected story.

    1. Read story.json from selected story directory
    2. Inject research data if available (statistics, quotes, context)
    3. Invoke Claude with scripting prompt
    4. Validate script (business rules)
    5. On validation failure: retry once with feedback, then flag for review
    6. Write ScriptResult to data/selected/{story_id}/script.json

    Returns path to script output file.
    """
    # Read story
    story_path = selected_story_path(story_id, "story.json")
    story = read_json(story_path, SelectedStory)

    input_data = (
        f"Story title: {story.title}\n"
        f"Source: {story.source_name}\n"
        f"Angle: {story.angle}\n"
        f"URL: {story.url}\n\n"
        f"Full article content:\n{story.content}\n"
    )

    # Inject research data for richer scripts
    if research and (research.statistics or research.key_quotes or research.additional_context):
        import json

        input_data += "\n\nRESEARCH DATA (use these real facts in your script):\n"
        if research.statistics:
            stats = [{"label": s.label, "value": s.value, "context": s.context} for s in research.statistics]
            input_data += f"Statistics: {json.dumps(stats)}\n"
        if research.timeline:
            events = [{"date": e.date, "description": e.description} for e in research.timeline]
            input_data += f"Timeline: {json.dumps(events)}\n"
        if research.key_quotes:
            quotes = [{"text": q.text, "speaker": q.speaker} for q in research.key_quotes]
            input_data += f"Key Quotes: {json.dumps(quotes)}\n"
        if research.geo_references:
            regions = [g.region for g in research.geo_references]
            input_data += f"Geographic regions: {', '.join(regions)}\n"
        if research.additional_context:
            input_data += f"Background context: {research.additional_context}\n"

    # Inject rewrite feedback if this is a revision
    if rewrite_feedback:
        input_data += f"\n\nREWRITE INSTRUCTIONS (fix these issues from fact-check/bias review):\n{rewrite_feedback}\n"

    script: Script | None = None
    validation_errors: list[str] = []

    # First attempt
    try:
        script = await _invoke_scripting(input_data, story_id)
        validation_errors = validate_script(script)
    except (ClaudeInvocationError, ClaudeValidationError) as e:
        logger.warning(
            "Script generation failed on first attempt",
            extra={"story_id": story_id, "error": str(e)},
        )

    # Retry with feedback if validation failed
    if validation_errors and script is not None:
        logger.info(
            "Script validation failed, retrying with feedback",
            extra={
                "story_id": story_id,
                "errors": validation_errors,
            },
        )

        feedback = (
            f"The previous script had these issues:\n"
            + "\n".join(f"- {e}" for e in validation_errors)
            + "\n\nPlease fix these issues and regenerate the script."
        )

        try:
            script = await _invoke_scripting(input_data + "\n\n" + feedback, story_id)
            validation_errors = validate_script(script)
        except (ClaudeInvocationError, ClaudeValidationError) as e:
            logger.warning(
                "Script generation failed on retry",
                extra={"story_id": story_id, "error": str(e)},
            )

    # If still failing, log for human review but save what we have
    if validation_errors:
        logger.warning(
            "Script still has validation issues after retry — flagging for review",
            extra={
                "story_id": story_id,
                "errors": validation_errors,
            },
        )

    if script is None:
        raise ScriptValidationError(
            f"Failed to generate any script for story {story_id}"
        )

    # Write output
    script_result = ScriptResult(
        run_id=run_id,
        story_id=story_id,
        script=script,
    )

    output_path = selected_story_path(story_id, "script.json")
    write_json(output_path, script_result)

    logger.info(
        "Script generated",
        extra={
            "story_id": story_id,
            "word_count": script.word_count,
            "duration": script.estimated_duration_seconds,
            "has_warnings": bool(validation_errors),
        },
    )

    return output_path
