"""Tests for ComfyUI client."""

from __future__ import annotations

import httpx
import respx

from src.assets.comfyui import check_comfyui_available, _build_flux_workflow


class TestCheckComfyuiAvailable:
    @respx.mock
    async def test_available(self) -> None:
        respx.get("http://localhost:8188/system_stats").mock(
            return_value=httpx.Response(200, json={"system": {}})
        )
        assert await check_comfyui_available() is True

    @respx.mock
    async def test_unavailable(self) -> None:
        respx.get("http://localhost:8188/system_stats").mock(
            side_effect=httpx.ConnectError("refused")
        )
        assert await check_comfyui_available() is False

    @respx.mock
    async def test_server_error(self) -> None:
        respx.get("http://localhost:8188/system_stats").mock(
            return_value=httpx.Response(500)
        )
        assert await check_comfyui_available() is False


class TestBuildFluxWorkflow:
    def test_structure(self) -> None:
        workflow = _build_flux_workflow("test prompt", 1080, 1920, 4)
        assert "3" in workflow  # KSampler
        assert "4" in workflow  # Checkpoint loader
        assert "5" in workflow  # Empty latent
        assert "6" in workflow  # CLIP positive
        assert workflow["5"]["inputs"]["width"] == 1080
        assert workflow["5"]["inputs"]["height"] == 1920
        assert workflow["6"]["inputs"]["text"] == "test prompt"
        assert workflow["3"]["inputs"]["steps"] == 4
