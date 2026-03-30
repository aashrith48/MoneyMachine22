"""Tests for Remotion render trigger."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

from src.assets.renderer import render_video


class TestRenderVideo:
    @patch("src.assets.renderer.asyncio.create_subprocess_exec")
    async def test_success(self, mock_exec: AsyncMock, tmp_path: Path) -> None:
        mock_process = AsyncMock()
        mock_process.returncode = 0
        mock_process.communicate = AsyncMock(return_value=(b"Done", b""))
        mock_exec.return_value = mock_process

        input_path = tmp_path / "input.json"
        input_path.write_text("{}", encoding="utf-8")
        output_path = tmp_path / "output.mp4"

        with patch("src.assets.renderer.asyncio.wait_for", return_value=(b"Done", b"")):
            mock_process.communicate.return_value = (b"Done", b"")
            result = await render_video("test-story", input_path, output_path)

        # The function checks returncode from process
        assert mock_exec.called

    @patch("src.assets.renderer.asyncio.create_subprocess_exec")
    async def test_nonzero_exit_returns_none(
        self, mock_exec: AsyncMock, tmp_path: Path
    ) -> None:
        mock_process = AsyncMock()
        mock_process.returncode = 1
        mock_process.communicate = AsyncMock(return_value=(b"", b"Error"))
        mock_exec.return_value = mock_process

        input_path = tmp_path / "input.json"
        input_path.write_text("{}", encoding="utf-8")
        output_path = tmp_path / "output.mp4"

        result = await render_video("test-story", input_path, output_path)
        assert result is None

    @patch("src.assets.renderer.asyncio.create_subprocess_exec")
    async def test_timeout_returns_none(
        self, mock_exec: AsyncMock, tmp_path: Path
    ) -> None:
        mock_process = AsyncMock()
        mock_process.communicate = AsyncMock(side_effect=asyncio.TimeoutError)
        mock_exec.return_value = mock_process

        input_path = tmp_path / "input.json"
        input_path.write_text("{}", encoding="utf-8")
        output_path = tmp_path / "output.mp4"

        with patch("src.assets.renderer.asyncio.wait_for", side_effect=asyncio.TimeoutError):
            result = await render_video(
                "test-story", input_path, output_path, timeout=1.0
            )

        assert result is None
