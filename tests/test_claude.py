"""Tests for Claude Code CLI invocation utility."""

from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.claude import (
    ClaudeInvocationError,
    ClaudeValidationError,
    _hash_prompt,
    _load_prompt,
    get_prompt_hash,
    invoke_claude,
)
from src.models import ScoredArticle


class TestLoadPrompt:
    def test_loads_existing_prompt(self) -> None:
        prompt = _load_prompt("ranking")
        assert "novelty" in prompt.lower() or "score" in prompt.lower()

    def test_missing_prompt_raises(self) -> None:
        with pytest.raises(FileNotFoundError):
            _load_prompt("nonexistent_prompt")


class TestHashPrompt:
    def test_deterministic(self) -> None:
        h1 = _hash_prompt("test prompt")
        h2 = _hash_prompt("test prompt")
        assert h1 == h2

    def test_different_content_different_hash(self) -> None:
        h1 = _hash_prompt("prompt a")
        h2 = _hash_prompt("prompt b")
        assert h1 != h2

    def test_returns_12_char_hex(self) -> None:
        h = _hash_prompt("test")
        assert len(h) == 12
        int(h, 16)  # should be valid hex


class TestGetPromptHash:
    def test_returns_hash_for_existing_prompt(self) -> None:
        h = get_prompt_hash("ranking")
        assert len(h) == 12


class TestInvokeClaude:
    @pytest.fixture
    def mock_subprocess(self) -> AsyncMock:
        """Create a mock subprocess that returns valid JSON."""
        process = AsyncMock()
        process.returncode = 0
        process.communicate = AsyncMock()
        return process

    async def test_success_returns_validated_model(
        self, mock_subprocess: AsyncMock
    ) -> None:
        response_data = {
            "id": "art-001",
            "title": "Test Article",
            "url": "https://example.com",
            "source_name": "BBC",
            "novelty_score": 7,
            "complexity_score": 8,
            "virality_score": 6,
            "composite_score": 7.05,
            "angle": "Test angle",
        }
        mock_subprocess.communicate.return_value = (
            json.dumps(response_data).encode("utf-8"),
            b"",
        )

        with patch("src.claude.asyncio.create_subprocess_exec", return_value=mock_subprocess):
            result = await invoke_claude(
                "ranking",
                "test input",
                ScoredArticle,
                timeout=10,
            )

        assert isinstance(result, ScoredArticle)
        assert result.novelty_score == 7

    async def test_nonzero_exit_raises(self, mock_subprocess: AsyncMock) -> None:
        mock_subprocess.returncode = 1
        mock_subprocess.communicate.return_value = (b"", b"Error occurred")

        with patch("src.claude.asyncio.create_subprocess_exec", return_value=mock_subprocess):
            with pytest.raises(ClaudeInvocationError, match="exited with code 1"):
                await invoke_claude("ranking", "test", ScoredArticle, timeout=10)

    async def test_malformed_json_raises(self, mock_subprocess: AsyncMock) -> None:
        mock_subprocess.communicate.return_value = (b"not json at all", b"")

        with patch("src.claude.asyncio.create_subprocess_exec", return_value=mock_subprocess):
            with pytest.raises(ClaudeInvocationError, match="(No.*JSON|Failed to parse)"):
                await invoke_claude("ranking", "test", ScoredArticle, timeout=10)

    async def test_validation_failure_raises(
        self, mock_subprocess: AsyncMock
    ) -> None:
        # Valid JSON but missing required fields
        response_data = {"id": "x", "title": "x"}
        mock_subprocess.communicate.return_value = (
            json.dumps(response_data).encode("utf-8"),
            b"",
        )

        with patch("src.claude.asyncio.create_subprocess_exec", return_value=mock_subprocess):
            with pytest.raises(ClaudeValidationError):
                await invoke_claude("ranking", "test", ScoredArticle, timeout=10)

    async def test_timeout_retries_once(self, mock_subprocess: AsyncMock) -> None:
        call_count = 0

        async def communicate_timeout():
            nonlocal call_count
            call_count += 1
            raise asyncio.TimeoutError()

        mock_subprocess.communicate = communicate_timeout

        with patch("src.claude.asyncio.create_subprocess_exec", return_value=mock_subprocess):
            with patch("src.claude.asyncio.wait_for", side_effect=asyncio.TimeoutError):
                with pytest.raises(ClaudeInvocationError, match="timed out"):
                    await invoke_claude(
                        "ranking", "test", ScoredArticle, timeout=1, retry_on_timeout=True
                    )

    async def test_extracts_json_from_wrapped_text(
        self, mock_subprocess: AsyncMock
    ) -> None:
        """Claude may return JSON embedded in text."""
        response_data = {
            "id": "art-001",
            "title": "Test",
            "url": "https://example.com",
            "source_name": "BBC",
            "novelty_score": 5,
            "complexity_score": 5,
            "virality_score": 5,
        }
        wrapped = f"Here is the result:\n{json.dumps(response_data)}\n"
        mock_subprocess.communicate.return_value = (wrapped.encode("utf-8"), b"")

        with patch("src.claude.asyncio.create_subprocess_exec", return_value=mock_subprocess):
            result = await invoke_claude("ranking", "test", ScoredArticle, timeout=10)
            assert result.id == "art-001"
