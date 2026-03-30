"""Shared Claude Code CLI invocation utility.

All pipeline stages that need AI use this single utility.
Invokes Claude Code via subprocess, parses JSON output, validates with Pydantic.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from src.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

PROMPTS_DIR = PROJECT_ROOT / "config" / "prompts"


class ClaudeInvocationError(Exception):
    """Raised when Claude Code CLI invocation fails."""


class ClaudeValidationError(Exception):
    """Raised when Claude Code response fails Pydantic validation."""


def _strip_markdown_code_blocks(text: str) -> str:
    """Strip markdown code fences from text (```json ... ``` or ``` ... ```)."""
    import re

    # Match ```json\n...\n``` or ```\n...\n```
    pattern = r"```(?:json)?\s*\n?(.*?)\n?\s*```"
    match = re.search(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def _extract_json(text: str) -> dict | list:
    """Extract the first JSON object or array from text."""
    # Try object first
    json_start = text.find("{")
    json_end = text.rfind("}") + 1
    if json_start == -1:
        json_start = text.find("[")
        json_end = text.rfind("]") + 1

    if json_start >= 0 and json_end > json_start:
        try:
            return json.loads(text[json_start:json_end])
        except json.JSONDecodeError:
            pass

    raise ClaudeInvocationError(f"No valid JSON found in Claude output: {text[:200]}")


def _load_prompt(prompt_name: str) -> str:
    """Load a prompt file from config/prompts/{prompt_name}.txt"""
    prompt_path = PROMPTS_DIR / f"{prompt_name}.txt"
    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")
    return prompt_path.read_text(encoding="utf-8")


def _hash_prompt(prompt_text: str) -> str:
    """Generate SHA-256 hash of prompt text for reproducibility tracking."""
    return hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()[:12]


async def invoke_claude(
    prompt_name: str,
    input_data: str,
    response_model: type[T],
    timeout: int = 120,
    retry_on_timeout: bool = True,
    model: str | None = None,
) -> T:
    """Invoke Claude Code CLI and return a validated Pydantic model.

    Args:
        prompt_name: Name of the prompt file (without .txt extension)
        input_data: The data to send along with the prompt
        response_model: Pydantic model class to validate the response
        timeout: Timeout in seconds for the subprocess
        retry_on_timeout: Whether to retry once on timeout
        model: Claude model to use ("opus", "sonnet", "haiku", or full model ID)

    Returns:
        Validated Pydantic model instance

    Raises:
        ClaudeInvocationError: If subprocess fails or times out
        ClaudeValidationError: If response fails Pydantic validation
    """
    prompt_text = _load_prompt(prompt_name)
    prompt_hash = _hash_prompt(prompt_text)

    logger.info(
        "Invoking Claude Code",
        extra={
            "prompt_name": prompt_name,
            "prompt_hash": prompt_hash,
            "timeout": timeout,
            "model": model or "default",
        },
    )

    full_prompt = f"{prompt_text}\n\n---\n\nInput data:\n{input_data}"

    cmd = [
        "claude",
        "--print",
        "--output-format", "json",
    ]
    if model:
        cmd.extend(["--model", model])
    cmd.extend(["-p", full_prompt])

    attempt = 0
    max_attempts = 2 if retry_on_timeout else 1

    while attempt < max_attempts:
        attempt += 1
        try:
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
                    f"Claude Code exited with code {process.returncode}: {error_msg}"
                )

            raw_output = stdout.decode("utf-8").strip()

            # Parse the JSON envelope from Claude Code --output-format json
            try:
                response_data = json.loads(raw_output)
            except json.JSONDecodeError as e:
                # If the output isn't valid JSON at all, try to extract it
                try:
                    response_data = _extract_json(raw_output)
                except ClaudeInvocationError:
                    raise ClaudeInvocationError(
                        f"Failed to parse Claude output as JSON: {e}"
                    ) from e

            # Claude --output-format json wraps in {"type":"result","result":"..."}
            # The "result" field is a string that may contain markdown code blocks
            if isinstance(response_data, dict) and "result" in response_data:
                # Check for errors in the envelope
                if response_data.get("is_error"):
                    raise ClaudeInvocationError(
                        f"Claude returned error: {response_data.get('result', 'unknown')}"
                    )

                result_text = response_data["result"]
                if isinstance(result_text, str):
                    # Strip markdown code blocks (```json ... ```)
                    cleaned = _strip_markdown_code_blocks(result_text)
                    try:
                        response_data = json.loads(cleaned)
                    except json.JSONDecodeError:
                        # Try extracting JSON from the cleaned text
                        response_data = _extract_json(cleaned)

            # Validate with Pydantic
            try:
                validated = response_model.model_validate(response_data)
            except ValidationError as e:
                raise ClaudeValidationError(
                    f"Claude response failed validation for {response_model.__name__}: {e}"
                ) from e

            logger.info(
                "Claude invocation succeeded",
                extra={
                    "prompt_name": prompt_name,
                    "prompt_hash": prompt_hash,
                    "response_model": response_model.__name__,
                },
            )

            return validated

        except asyncio.TimeoutError:
            if attempt < max_attempts:
                logger.warning(
                    "Claude invocation timed out, retrying",
                    extra={
                        "prompt_name": prompt_name,
                        "attempt": attempt,
                        "timeout": timeout,
                    },
                )
                continue
            raise ClaudeInvocationError(
                f"Claude Code timed out after {timeout}s (attempt {attempt}/{max_attempts})"
            )

    # Should never reach here, but satisfy type checker
    raise ClaudeInvocationError("Unexpected: all attempts exhausted")


async def invoke_claude_list(
    prompt_name: str,
    input_data: str,
    item_model: type[T],
    timeout: int = 120,
    retry_on_timeout: bool = True,
    model: str | None = None,
) -> list[T]:
    """Invoke Claude Code CLI and return a validated list of Pydantic models.

    Use when the prompt returns a JSON array (e.g., ranking returns array of scored articles).
    """
    prompt_text = _load_prompt(prompt_name)
    prompt_hash = _hash_prompt(prompt_text)
    full_prompt = f"{prompt_text}\n\n---\n\nInput data:\n{input_data}"

    cmd = [
        "claude",
        "--print",
        "--output-format", "json",
    ]
    if model:
        cmd.extend(["--model", model])
    cmd.extend(["-p", full_prompt])

    attempt = 0
    max_attempts = 2 if retry_on_timeout else 1

    while attempt < max_attempts:
        attempt += 1
        try:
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
                    f"Claude Code exited with code {process.returncode}: {error_msg}"
                )

            raw_output = stdout.decode("utf-8").strip()

            # Parse the JSON envelope
            try:
                response_data = json.loads(raw_output)
            except json.JSONDecodeError:
                response_data = _extract_json(raw_output)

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
                        response_data = json.loads(cleaned)
                    except json.JSONDecodeError:
                        response_data = _extract_json(cleaned)

            # Validate as list
            if not isinstance(response_data, list):
                raise ClaudeValidationError(
                    f"Expected JSON array, got {type(response_data).__name__}"
                )

            validated = [item_model.model_validate(item) for item in response_data]

            logger.info(
                "Claude list invocation succeeded",
                extra={
                    "prompt_name": prompt_name,
                    "prompt_hash": prompt_hash,
                    "items": len(validated),
                },
            )
            return validated

        except asyncio.TimeoutError:
            if attempt < max_attempts:
                logger.warning(
                    "Claude invocation timed out, retrying",
                    extra={"prompt_name": prompt_name, "attempt": attempt},
                )
                continue
            raise ClaudeInvocationError(
                f"Claude Code timed out after {timeout}s (attempt {attempt}/{max_attempts})"
            )

    raise ClaudeInvocationError("Unexpected: all attempts exhausted")


def get_prompt_hash(prompt_name: str) -> str:
    """Get the hash of a prompt file for reproducibility tracking."""
    prompt_text = _load_prompt(prompt_name)
    return _hash_prompt(prompt_text)
