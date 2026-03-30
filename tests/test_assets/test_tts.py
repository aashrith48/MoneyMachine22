"""Tests for edge-tts voiceover generation."""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, patch

from src.assets.tts import generate_voiceover


class TestGenerateVoiceover:
    async def test_success(self, tmp_path: Path) -> None:
        output = tmp_path / "voiceover.mp3"

        # Create a mock edge_tts module
        mock_edge_tts = ModuleType("edge_tts")
        mock_comm = AsyncMock()
        mock_edge_tts.Communicate = MagicMock(return_value=mock_comm)

        with patch.dict(sys.modules, {"edge_tts": mock_edge_tts}):
            result = await generate_voiceover("Test script text.", output)

        assert result == output
        mock_edge_tts.Communicate.assert_called_once_with(
            "Test script text.", "en-US-AndrewMultilingualNeural"
        )
        mock_comm.save.assert_called_once_with(str(output))

    async def test_failure_returns_none(self, tmp_path: Path) -> None:
        output = tmp_path / "voiceover.mp3"

        mock_edge_tts = ModuleType("edge_tts")
        mock_comm = AsyncMock()
        mock_comm.save.side_effect = Exception("TTS failed")
        mock_edge_tts.Communicate = MagicMock(return_value=mock_comm)

        with patch.dict(sys.modules, {"edge_tts": mock_edge_tts}):
            result = await generate_voiceover("Test text.", output)

        assert result is None

    async def test_custom_voice(self, tmp_path: Path) -> None:
        output = tmp_path / "voiceover.mp3"

        mock_edge_tts = ModuleType("edge_tts")
        mock_comm = AsyncMock()
        mock_edge_tts.Communicate = MagicMock(return_value=mock_comm)

        with patch.dict(sys.modules, {"edge_tts": mock_edge_tts}):
            result = await generate_voiceover(
                "Text.", output, voice="en-US-JennyNeural"
            )

        assert result == output
        mock_edge_tts.Communicate.assert_called_once_with(
            "Text.", "en-US-JennyNeural"
        )
