"""Tests for ComfyUI image generation."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import respx

from src.assets.comfyui import generate_image


class TestGenerateImage:
    @respx.mock
    async def test_comfyui_unavailable(self, tmp_path: Path) -> None:
        # POST to /prompt fails
        respx.post("http://localhost:8188/prompt").mock(
            side_effect=httpx.ConnectError("refused")
        )

        result = await generate_image(
            "test prompt", tmp_path / "out.png", timeout=5.0
        )
        assert result is None

    @respx.mock
    async def test_no_prompt_id(self, tmp_path: Path) -> None:
        respx.post("http://localhost:8188/prompt").mock(
            return_value=httpx.Response(200, json={})
        )

        result = await generate_image(
            "test prompt", tmp_path / "out.png", timeout=5.0
        )
        assert result is None

    @respx.mock
    async def test_timeout(self, tmp_path: Path) -> None:
        respx.post("http://localhost:8188/prompt").mock(
            return_value=httpx.Response(200, json={"prompt_id": "p123"})
        )
        # History always returns empty — will timeout
        respx.get("http://localhost:8188/history/p123").mock(
            return_value=httpx.Response(200, json={})
        )

        result = await generate_image(
            "test prompt", tmp_path / "out.png", timeout=3.0
        )
        assert result is None

    @respx.mock
    async def test_success(self, tmp_path: Path) -> None:
        respx.post("http://localhost:8188/prompt").mock(
            return_value=httpx.Response(200, json={"prompt_id": "p123"})
        )
        respx.get("http://localhost:8188/history/p123").mock(
            return_value=httpx.Response(200, json={
                "p123": {
                    "outputs": {
                        "9": {
                            "images": [{"filename": "out.png", "subfolder": ""}]
                        }
                    }
                }
            })
        )
        respx.get("http://localhost:8188/view").mock(
            return_value=httpx.Response(200, content=b"FAKE_PNG_DATA")
        )

        output = tmp_path / "out.png"
        result = await generate_image("test prompt", output, timeout=10.0)

        assert result == output
        assert output.read_bytes() == b"FAKE_PNG_DATA"
