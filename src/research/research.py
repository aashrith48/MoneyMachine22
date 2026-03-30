"""Research stage — deep topic research with web search.

Uses Claude Code CLI with WebSearch + WebFetch tools enabled to research
the story topic beyond the single article. Extracts statistics, timeline,
comparisons, geographic references, key quotes, and background context
from multiple web sources.

This is the most expensive pipeline stage (~$0.50-0.80 per story) but
produces the highest quality improvement in output videos.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from src.claude import (
    ClaudeInvocationError,
    _load_prompt,
    _hash_prompt,
    _strip_markdown_code_blocks,
    _extract_json,
)
from src.models import ResearchBundle, SelectedStory
from src.storage.json_store import read_json, selected_story_path, write_json

logger = logging.getLogger(__name__)


async def _invoke_claude_with_tools(
    prompt: str,
    timeout: float = 180.0,
    model: str = "opus",
) -> dict:
    """Invoke Claude Code CLI with WebSearch + WebFetch tools enabled.

    Unlike invoke_claude(), this enables tool use so Claude can search
    the web for additional context beyond the provided article.
    """
    cmd = [
        "claude",
        "--print",
        "--output-format", "json",
        "--model", model,
        "--allowed-tools", "WebSearch", "WebFetch",
        "-p", prompt,
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    stdout, stderr = await asyncio.wait_for(
        process.communicate(),
        timeout=timeout,
    )

    if process.returncode != 0:
        error_msg = stderr.decode("utf-8", errors="replace").strip()
        raise ClaudeInvocationError(
            f"Claude research exited with code {process.returncode}: {error_msg}"
        )

    raw_output = stdout.decode("utf-8").strip()

    # Parse the JSON envelope
    response_data = json.loads(raw_output)

    # Unwrap Claude envelope
    if isinstance(response_data, dict) and "result" in response_data:
        if response_data.get("is_error"):
            raise ClaudeInvocationError(
                f"Claude returned error: {response_data.get('result', 'unknown')}"
            )
        result_text = response_data["result"]
        if isinstance(result_text, str):
            cleaned = _strip_markdown_code_blocks(result_text)
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError:
                return _extract_json(cleaned)

    return response_data


async def run_research(
    run_id: str,
    story_id: str,
    date: str,
) -> ResearchBundle:
    """Research a story topic using web search for deep context.

    1. Reads story.json for the article text and angle
    2. Invokes Claude with WebSearch + WebFetch enabled
    3. Claude researches the topic, finds statistics, timeline, context
    4. Returns structured ResearchBundle

    On failure, returns empty bundle (graceful degradation).
    """
    # Read story
    story_path = selected_story_path(story_id, "story.json")
    story = read_json(story_path, SelectedStory)

    # Load the research prompt template
    prompt_text = _load_prompt("research")
    prompt_hash = _hash_prompt(prompt_text)

    # Build the full prompt with story context
    full_prompt = (
        f"{prompt_text}\n\n"
        f"---\n\n"
        f"STORY TO RESEARCH:\n"
        f"Title: {story.title}\n"
        f"Source: {story.source_name}\n"
        f"Angle for video: {story.angle}\n"
        f"URL: {story.url}\n\n"
        f"ARTICLE TEXT:\n{story.content}\n\n"
        f"Use web search to find additional statistics, background context, "
        f"timeline events, and expert quotes beyond what's in this article. "
        f"Return ONLY the JSON object."
    )

    logger.info(
        "Starting deep research with web search",
        extra={
            "story_id": story_id,
            "prompt_hash": prompt_hash,
        },
    )

    try:
        data = await _invoke_claude_with_tools(full_prompt, timeout=180.0)

        # Validate with Pydantic
        bundle = ResearchBundle.model_validate(data)
        bundle = bundle.model_copy(update={"story_id": story_id})

        # Write output
        output_path = selected_story_path(story_id, "research.json")
        write_json(output_path, bundle)

        logger.info(
            "Research complete",
            extra={
                "story_id": story_id,
                "statistics": len(bundle.statistics),
                "timeline_events": len(bundle.timeline),
                "comparisons": len(bundle.comparisons),
                "geo_references": len(bundle.geo_references),
                "quotes": len(bundle.key_quotes),
            },
        )

        return bundle

    except Exception as e:
        logger.warning(
            "Research failed — proceeding without research data",
            extra={"story_id": story_id, "error": str(e)},
        )

        # Return empty bundle — pipeline continues without research
        empty = ResearchBundle(story_id=story_id)
        output_path = selected_story_path(story_id, "research.json")
        write_json(output_path, empty)

        return empty
