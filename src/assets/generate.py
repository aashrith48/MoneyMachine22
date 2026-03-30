"""Asset generation orchestrator.

Generates all visual and audio assets for a story's scenes.
Fallback chain: ComfyUI/Flux → Pexels → Pixabay → KINETIC_TEXT (no image).
GPU tasks sequential, HTTP tasks concurrent via TaskGroup.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

import httpx
from pydantic import BaseModel, Field

from src.assets import pexels, pixabay
from src.assets.comfyui import check_comfyui_available, generate_image
from src.config import Settings
from src.models import Scene, SceneType, ScenesPlan
from src.storage.json_store import read_json, selected_story_path

logger = logging.getLogger(__name__)


class AssetResult(BaseModel, frozen=True):
    """Result of asset generation for a single scene."""

    scene_number: int
    asset_type: str  # "ai_image", "stock_photo", "none"
    path: str | None = None
    source: str = ""  # "comfyui", "pexels", "pixabay", "fallback"
    query: str = ""


class AssetManifest(BaseModel, frozen=True):
    """Manifest of all generated assets for a story."""

    story_id: str
    assets: list[AssetResult] = Field(default_factory=list)
    comfyui_available: bool = False


# Scene types that need visual assets
NEEDS_IMAGE = {
    SceneType.PHOTO_MONTAGE,
    SceneType.TITLE_CARD,
}

# Scene types that handle their own visuals (maps, charts, text)
SELF_CONTAINED = {
    SceneType.KINETIC_TEXT,
    SceneType.MAP_HIGHLIGHT,
    SceneType.DATA_CHART,
    SceneType.TIMELINE,
    SceneType.COMPARISON,
    SceneType.QUOTE_CARD,
}


async def generate_assets(
    story_id: str,
    settings: Settings,
) -> AssetManifest:
    """Generate all visual assets for a story's scenes.

    GPU tasks (ComfyUI) run sequentially.
    HTTP tasks (Pexels, Pixabay) run concurrently via TaskGroup.
    Fallback chain: ComfyUI → Pexels → Pixabay → no image (KINETIC_TEXT fallback).
    """
    scenes_plan = read_json(
        selected_story_path(story_id, "scenes.json"), ScenesPlan
    )

    assets_dir = selected_story_path(story_id, "assets")
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Check ComfyUI availability at start (early warning)
    comfyui_ok = await check_comfyui_available(settings.comfyui_url)
    if not comfyui_ok:
        logger.warning(
            "ComfyUI not available — will use stock images only",
            extra={"story_id": story_id},
        )

    results: list[AssetResult] = []

    async with httpx.AsyncClient() as client:
        for scene in scenes_plan.scenes:
            if scene.type in SELF_CONTAINED:
                results.append(
                    AssetResult(
                        scene_number=scene.scene_number,
                        asset_type="none",
                        source="self_contained",
                    )
                )
                continue

            # Try to generate/find an image for this scene
            result = await _generate_scene_asset(
                scene=scene,
                assets_dir=assets_dir,
                client=client,
                settings=settings,
                comfyui_ok=comfyui_ok,
            )
            results.append(result)

    manifest = AssetManifest(
        story_id=story_id,
        assets=results,
        comfyui_available=comfyui_ok,
    )

    # Write manifest
    manifest_path = selected_story_path(story_id, "assets/manifest.json")
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        manifest.model_dump_json(indent=2), encoding="utf-8"
    )

    logger.info(
        "Asset generation complete",
        extra={
            "story_id": story_id,
            "total_scenes": len(scenes_plan.scenes),
            "images_generated": sum(1 for r in results if r.path),
            "comfyui_used": sum(1 for r in results if r.source == "comfyui"),
            "stock_used": sum(1 for r in results if r.source in ("pexels", "pixabay")),
        },
    )

    return manifest


async def _generate_scene_asset(
    scene: Scene,
    assets_dir: Path,
    client: httpx.AsyncClient,
    settings: Settings,
    comfyui_ok: bool,
) -> AssetResult:
    """Generate asset for a single scene with full fallback chain."""
    query = scene.stock_search_query or scene.visual_description or scene.text_overlay
    if not query:
        return AssetResult(
            scene_number=scene.scene_number,
            asset_type="none",
            source="no_query",
        )

    filename = f"scene_{scene.scene_number:02d}.png"
    output_path = assets_dir / filename

    # 1. Try ComfyUI/Flux (GPU, sequential)
    if comfyui_ok:
        # Content policy: no real people in AI prompts
        safe_prompt = f"abstract editorial illustration: {query}, dark moody lighting, cinematic"
        result = await generate_image(
            safe_prompt,
            output_path,
            comfyui_url=settings.comfyui_url,
        )
        if result:
            return AssetResult(
                scene_number=scene.scene_number,
                asset_type="ai_image",
                path=str(result),
                source="comfyui",
                query=query,
            )

    # 2. Try Pexels (HTTP, could be concurrent but keeping sequential for simplicity)
    pexels_results = await pexels.search_photos(
        query, settings.pexels_api_key, client
    )
    if pexels_results:
        downloaded = await pexels.download_photo(
            pexels_results[0]["url"], output_path, client
        )
        if downloaded:
            return AssetResult(
                scene_number=scene.scene_number,
                asset_type="stock_photo",
                path=str(downloaded),
                source="pexels",
                query=query,
            )

    # 3. Try Pixabay (HTTP fallback)
    pixabay_results = await pixabay.search_photos(
        query, settings.pixabay_api_key, client
    )
    if pixabay_results:
        downloaded = await pixabay.download_photo(
            pixabay_results[0]["url"], output_path, client
        )
        if downloaded:
            return AssetResult(
                scene_number=scene.scene_number,
                asset_type="stock_photo",
                path=str(downloaded),
                source="pixabay",
                query=query,
            )

    # 4. Fallback — no image. Scene will use KINETIC_TEXT style.
    logger.warning(
        "No image found for scene — falling back to text-only",
        extra={
            "scene_number": scene.scene_number,
            "query": query[:80],
        },
    )
    return AssetResult(
        scene_number=scene.scene_number,
        asset_type="none",
        source="fallback",
        query=query,
    )
