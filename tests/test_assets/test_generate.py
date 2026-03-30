"""Tests for asset generation orchestrator."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

from src.assets.generate import generate_assets, AssetResult, NEEDS_IMAGE, SELF_CONTAINED
from src.config import Settings
from src.models import Scene, SceneType, ScenesPlan


def _make_plan(story_id: str = "test-story") -> ScenesPlan:
    return ScenesPlan(
        run_id="r1",
        story_id=story_id,
        total_duration_seconds=20.0,
        scenes=[
            Scene(scene_number=1, type=SceneType.TITLE_CARD, start_seconds=0,
                  duration_seconds=5, script_text="Hook",
                  stock_search_query="geopolitics news", transition_type="fade"),
            Scene(scene_number=2, type=SceneType.KINETIC_TEXT, start_seconds=5,
                  duration_seconds=10, script_text="Explanation", transition_type="fade"),
            Scene(scene_number=3, type=SceneType.MAP_HIGHLIGHT, start_seconds=15,
                  duration_seconds=5, script_text="Map", map_region="Iran",
                  transition_type="fade"),
        ],
    )


class TestGenerateAssets:
    @patch("src.assets.generate.check_comfyui_available", return_value=False)
    @patch("src.assets.generate.pexels.search_photos", return_value=[])
    @patch("src.assets.generate.pixabay.search_photos", return_value=[])
    @patch("src.assets.generate.read_json")
    async def test_fallback_chain_no_images(
        self,
        mock_read: AsyncMock,
        mock_pixabay: AsyncMock,
        mock_pexels: AsyncMock,
        mock_comfyui: AsyncMock,
        tmp_path: Path,
    ) -> None:
        mock_read.return_value = _make_plan()

        settings = Settings(
            data_dir=tmp_path,
            pexels_api_key="",
            pixabay_api_key="",
        )

        with patch("src.assets.generate.selected_story_path",
                    side_effect=lambda sid, f: tmp_path / "selected" / sid / f):
            manifest = await generate_assets("test-story", settings)

        assert manifest.story_id == "test-story"
        assert not manifest.comfyui_available
        # KINETIC_TEXT and MAP_HIGHLIGHT are self-contained (no image needed)
        self_contained = [a for a in manifest.assets if a.source == "self_contained"]
        assert len(self_contained) == 2  # KINETIC_TEXT + MAP_HIGHLIGHT

    @patch("src.assets.generate.check_comfyui_available", return_value=False)
    @patch("src.assets.generate.pixabay.search_photos", return_value=[])
    @patch("src.assets.generate.pexels.search_photos")
    @patch("src.assets.generate.pexels.download_photo")
    @patch("src.assets.generate.read_json")
    async def test_pexels_fallback(
        self,
        mock_read: AsyncMock,
        mock_download: AsyncMock,
        mock_search: AsyncMock,
        mock_pixabay: AsyncMock,
        mock_comfyui: AsyncMock,
        tmp_path: Path,
    ) -> None:
        mock_read.return_value = _make_plan()
        mock_search.return_value = [{"url": "https://pexels.com/photo.jpg"}]
        mock_download.return_value = tmp_path / "photo.jpg"

        settings = Settings(
            data_dir=tmp_path,
            pexels_api_key="test-key",
        )

        with patch("src.assets.generate.selected_story_path",
                    side_effect=lambda sid, f: tmp_path / "selected" / sid / f):
            manifest = await generate_assets("test-story", settings)

        stock = [a for a in manifest.assets if a.source == "pexels"]
        assert len(stock) == 1


class TestSceneTypeCategories:
    def test_self_contained_types(self) -> None:
        assert SceneType.KINETIC_TEXT in SELF_CONTAINED
        assert SceneType.MAP_HIGHLIGHT in SELF_CONTAINED
        assert SceneType.DATA_CHART in SELF_CONTAINED

    def test_needs_image_types(self) -> None:
        assert SceneType.PHOTO_MONTAGE in NEEDS_IMAGE
        assert SceneType.TITLE_CARD in NEEDS_IMAGE
