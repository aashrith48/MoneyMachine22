"""Tests for visual evidence gathering stage."""

from __future__ import annotations

import json
import sys
from unittest.mock import MagicMock

# Mock playwright before importing gather.py (playwright is optional/heavy dependency)
if "playwright" not in sys.modules:
    _pw_mock = MagicMock()
    sys.modules["playwright"] = _pw_mock
    sys.modules["playwright.async_api"] = _pw_mock
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.models import (
    ResearchBundle,
    SelectedStory,
    Statistic,
    GeoReference,
    KeyQuote,
    VisualEvidence,
    VisualEvidenceManifest,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_story() -> SelectedStory:
    return SelectedStory(
        story_id="eu-sanctions-russia",
        slug="eu-sanctions-russia",
        title="EU Imposes New Sanctions on Russia",
        url="https://example.com/eu-sanctions",
        source_name="BBC World News",
        content="The EU announced a new round of sanctions targeting Russian energy exports.",
        angle="Breaking down the energy sanctions",
        composite_score=7.5,
    )


@pytest.fixture
def sample_research() -> ResearchBundle:
    return ResearchBundle(
        story_id="eu-sanctions-russia",
        statistics=[
            Statistic(label="GDP Impact", value="-2.3%", source="World Bank"),
        ],
        geo_references=[
            GeoReference(region="Eastern Europe", relevance="affected region"),
        ],
        key_quotes=[
            KeyQuote(
                text="This will reshape global energy markets.",
                speaker="EU Commissioner",
                source="Reuters",
            ),
        ],
    )


@pytest.fixture
def plan_items() -> list[dict]:
    return [
        {
            "evidence_type": "article_screenshot",
            "url": "https://example.com/eu-sanctions",
            "description": "Source article screenshot",
            "relevance": "hook",
            "capture_instructions": "headline and top section",
            "attribution": "BBC World News",
        },
        {
            "evidence_type": "chart",
            "url": "https://example.com/chart.png",
            "description": "Gas price chart",
            "relevance": "context",
            "attribution": "Trading Economics",
        },
    ]


# ---------------------------------------------------------------------------
# Helpers to build Playwright mocks
# ---------------------------------------------------------------------------


def _make_playwright_mock(screenshot_succeeds: bool = True) -> MagicMock:
    """Build a mock async_playwright context manager."""
    mock_page = AsyncMock()
    if screenshot_succeeds:
        mock_page.screenshot = AsyncMock()
    else:
        mock_page.screenshot = AsyncMock(side_effect=Exception("navigation failed"))
    mock_page.goto = AsyncMock()
    mock_page.wait_for_timeout = AsyncMock()
    mock_page.close = AsyncMock()
    mock_page.evaluate = AsyncMock(return_value=[])
    mock_page.locator = MagicMock(return_value=MagicMock(
        first=AsyncMock(is_visible=AsyncMock(return_value=False))
    ))

    mock_context = AsyncMock()
    mock_context.new_page = AsyncMock(return_value=mock_page)

    mock_browser = AsyncMock()
    mock_browser.new_context = AsyncMock(return_value=mock_context)
    mock_browser.close = AsyncMock()

    mock_playwright_instance = AsyncMock()
    mock_playwright_instance.chromium = AsyncMock()
    mock_playwright_instance.chromium.launch = AsyncMock(return_value=mock_browser)

    mock_pw_cm = AsyncMock()
    mock_pw_cm.__aenter__ = AsyncMock(return_value=mock_playwright_instance)
    mock_pw_cm.__aexit__ = AsyncMock(return_value=False)

    return mock_pw_cm, mock_browser, mock_context, mock_page


# ---------------------------------------------------------------------------
# _plan_evidence tests
# ---------------------------------------------------------------------------


class TestPlanEvidence:
    async def test_happy_path_returns_plan_list(self, sample_story: SelectedStory) -> None:
        from src.evidence.gather import _plan_evidence

        plan_data = [
            {"evidence_type": "article_screenshot", "url": "https://example.com"},
        ]
        mock_proc = AsyncMock()
        mock_proc.returncode = 0
        mock_proc.communicate = AsyncMock(
            return_value=(
                json.dumps({"result": json.dumps(plan_data)}).encode(),
                b"",
            )
        )

        with (
            patch("src.evidence.gather._load_prompt", return_value="Plan evidence for:"),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            result = await _plan_evidence(sample_story, research=None)

        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0]["url"] == "https://example.com"

    async def test_evidence_plan_key_parsed(self, sample_story: SelectedStory) -> None:
        """Handles {"evidence_plan": [...]} wrapper from Claude."""
        from src.evidence.gather import _plan_evidence

        plan_data = {"evidence_plan": [{"url": "https://charts.example.com"}]}
        mock_proc = AsyncMock()
        mock_proc.returncode = 0
        mock_proc.communicate = AsyncMock(
            return_value=(json.dumps(plan_data).encode(), b"")
        )

        with (
            patch("src.evidence.gather._load_prompt", return_value="plan"),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            result = await _plan_evidence(sample_story, research=None)

        assert result == [{"url": "https://charts.example.com"}]

    async def test_nonzero_returncode_raises(self, sample_story: SelectedStory) -> None:
        from src.evidence.gather import _plan_evidence
        from src.claude import ClaudeInvocationError

        mock_proc = AsyncMock()
        mock_proc.returncode = 1
        mock_proc.communicate = AsyncMock(return_value=(b"", b"claude error"))

        with (
            patch("src.evidence.gather._load_prompt", return_value="plan"),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            with pytest.raises(ClaudeInvocationError):
                await _plan_evidence(sample_story, research=None)

    async def test_with_research_includes_statistics_in_prompt(
        self, sample_story: SelectedStory, sample_research: ResearchBundle
    ) -> None:
        """Research data is embedded in the prompt sent to Claude."""
        from src.evidence.gather import _plan_evidence

        captured_prompts: list[str] = []

        mock_proc = AsyncMock()
        mock_proc.returncode = 0
        mock_proc.communicate = AsyncMock(
            return_value=(json.dumps([]).encode(), b"")
        )

        original_exec = __import__("asyncio").create_subprocess_exec

        async def capture_exec(*args, **kwargs):
            # The prompt is the last positional arg (after -p)
            captured_prompts.append(args[-1] if args else "")
            return mock_proc

        with (
            patch("src.evidence.gather._load_prompt", return_value="evidence plan:"),
            patch("asyncio.create_subprocess_exec", side_effect=capture_exec),
        ):
            await _plan_evidence(sample_story, research=sample_research)

        assert len(captured_prompts) == 1
        prompt_text = captured_prompts[0]
        assert "GDP Impact" in prompt_text
        assert "Eastern Europe" in prompt_text
        assert "EU Commissioner" in prompt_text


# ---------------------------------------------------------------------------
# gather_evidence integration-style tests
# ---------------------------------------------------------------------------


class TestGatherEvidence:
    async def test_happy_path_returns_manifest(
        self,
        sample_story: SelectedStory,
        plan_items: list[dict],
        tmp_path: Path,
    ) -> None:
        from src.evidence.gather import gather_evidence

        mock_pw_cm, mock_browser, mock_context, mock_page = _make_playwright_mock(
            screenshot_succeeds=True
        )

        # Screenshot writes a PNG to disk when called
        async def fake_screenshot(path, **kwargs):
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_bytes(b"PNG")

        mock_page.screenshot = AsyncMock(side_effect=fake_screenshot)

        evidence_dir = tmp_path / "selected" / "eu-sanctions-russia" / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        manifest_path = tmp_path / "selected" / "eu-sanctions-russia" / "evidence_manifest.json"

        with (
            patch("src.evidence.gather.read_json", return_value=sample_story),
            patch("src.evidence.gather.selected_story_path") as mock_story_path,
            patch("src.evidence.gather._plan_evidence", return_value=plan_items),
            patch("src.evidence.gather.async_playwright", return_value=mock_pw_cm),
            patch("src.evidence.gather._download_image", return_value=None),
            patch("src.evidence.gather.write_json") as mock_write,
        ):
            def story_path_side_effect(story_id, filename):
                if filename == "story.json":
                    return tmp_path / "selected" / story_id / "story.json"
                if filename == "evidence":
                    return evidence_dir
                return tmp_path / "selected" / story_id / filename

            mock_story_path.side_effect = story_path_side_effect

            result = await gather_evidence(
                run_id="run-001",
                story_id="eu-sanctions-russia",
            )

        assert isinstance(result, VisualEvidenceManifest)
        assert result.story_id == "eu-sanctions-russia"
        mock_write.assert_called_once()

    async def test_planning_failure_falls_back_to_article_screenshot(
        self,
        sample_story: SelectedStory,
        tmp_path: Path,
    ) -> None:
        """When _plan_evidence raises, a fallback plan using story.url is used."""
        from src.evidence.gather import gather_evidence

        mock_pw_cm, mock_browser, mock_context, mock_page = _make_playwright_mock()

        async def fake_screenshot(path, **kwargs):
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_bytes(b"PNG")

        mock_page.screenshot = AsyncMock(side_effect=fake_screenshot)

        evidence_dir = tmp_path / "selected" / "eu-sanctions-russia" / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)

        with (
            patch("src.evidence.gather.read_json", return_value=sample_story),
            patch("src.evidence.gather.selected_story_path") as mock_story_path,
            patch(
                "src.evidence.gather._plan_evidence",
                side_effect=Exception("Claude unavailable"),
            ),
            patch("src.evidence.gather.async_playwright", return_value=mock_pw_cm),
            patch("src.evidence.gather._download_image", return_value=None),
            patch("src.evidence.gather.write_json"),
        ):
            def story_path_side_effect(story_id, filename):
                if filename == "story.json":
                    return tmp_path / "selected" / story_id / "story.json"
                if filename == "evidence":
                    return evidence_dir
                return tmp_path / "selected" / story_id / filename

            mock_story_path.side_effect = story_path_side_effect

            result = await gather_evidence(
                run_id="run-001",
                story_id="eu-sanctions-russia",
            )

        assert isinstance(result, VisualEvidenceManifest)
        # Fallback plan still produces a manifest (no crash)

    async def test_returns_empty_manifest_on_total_failure(
        self,
        sample_story: SelectedStory,
        tmp_path: Path,
    ) -> None:
        """Even if all captures fail, the manifest is returned (graceful degradation)."""
        from src.evidence.gather import gather_evidence

        mock_pw_cm, mock_browser, mock_context, mock_page = _make_playwright_mock(
            screenshot_succeeds=False
        )

        evidence_dir = tmp_path / "selected" / "eu-sanctions-russia" / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)

        plan = [
            {
                "evidence_type": "article_screenshot",
                "url": "https://example.com",
                "description": "test",
                "relevance": "hook",
                "attribution": "BBC",
            }
        ]

        with (
            patch("src.evidence.gather.read_json", return_value=sample_story),
            patch("src.evidence.gather.selected_story_path") as mock_story_path,
            patch("src.evidence.gather._plan_evidence", return_value=plan),
            patch("src.evidence.gather.async_playwright", return_value=mock_pw_cm),
            patch("src.evidence.gather._download_image", return_value=None),
            patch("src.evidence.gather.write_json"),
        ):
            def story_path_side_effect(story_id, filename):
                if filename == "story.json":
                    return tmp_path / "selected" / story_id / "story.json"
                if filename == "evidence":
                    return evidence_dir
                return tmp_path / "selected" / story_id / filename

            mock_story_path.side_effect = story_path_side_effect

            result = await gather_evidence(
                run_id="run-001",
                story_id="eu-sanctions-russia",
            )

        assert isinstance(result, VisualEvidenceManifest)
        # All screenshots failed, so evidence list should be empty or have only errors
        assert len(result.capture_errors) >= 1

    async def test_photo_url_uses_download_not_screenshot(
        self,
        sample_story: SelectedStory,
        tmp_path: Path,
    ) -> None:
        """Direct image URLs (photo type + image extension) use _download_image."""
        from src.evidence.gather import gather_evidence

        photo_plan = [
            {
                "evidence_type": "photo",
                "url": "https://cdn.example.com/image.jpg",
                "description": "Relevant photo",
                "relevance": "context",
                "attribution": "AP",
            }
        ]

        evidence_dir = tmp_path / "selected" / "eu-sanctions-russia" / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        downloaded_path = evidence_dir / "ev_00_photo.png"
        downloaded_path.write_bytes(b"PNG")

        mock_pw_cm, mock_browser, mock_context, mock_page = _make_playwright_mock()

        mock_download = AsyncMock(return_value=downloaded_path)
        mock_screenshot = AsyncMock()

        with (
            patch("src.evidence.gather.read_json", return_value=sample_story),
            patch("src.evidence.gather.selected_story_path") as mock_story_path,
            patch("src.evidence.gather._plan_evidence", return_value=photo_plan),
            patch("src.evidence.gather.async_playwright", return_value=mock_pw_cm),
            patch("src.evidence.gather._download_image", mock_download),
            patch(
                "src.evidence.gather._capture_screenshot_with_context",
                mock_screenshot,
            ),
            patch("src.evidence.gather.write_json"),
        ):
            def story_path_side_effect(story_id, filename):
                if filename == "story.json":
                    return tmp_path / "selected" / story_id / "story.json"
                if filename == "evidence":
                    return evidence_dir
                return tmp_path / "selected" / story_id / filename

            mock_story_path.side_effect = story_path_side_effect

            result = await gather_evidence(
                run_id="run-001",
                story_id="eu-sanctions-russia",
            )

        mock_download.assert_called()
        # Screenshot should not be called for direct image URLs
        mock_screenshot.assert_not_called()

    async def test_item_with_no_url_skipped(
        self,
        sample_story: SelectedStory,
        tmp_path: Path,
    ) -> None:
        """Plan items without a 'url' key are skipped without error."""
        from src.evidence.gather import gather_evidence

        bad_plan = [
            {"evidence_type": "article_screenshot", "url": "", "description": "no url"},
        ]

        evidence_dir = tmp_path / "selected" / "eu-sanctions-russia" / "evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)

        mock_pw_cm, mock_browser, mock_context, mock_page = _make_playwright_mock()

        with (
            patch("src.evidence.gather.read_json", return_value=sample_story),
            patch("src.evidence.gather.selected_story_path") as mock_story_path,
            patch("src.evidence.gather._plan_evidence", return_value=bad_plan),
            patch("src.evidence.gather.async_playwright", return_value=mock_pw_cm),
            patch("src.evidence.gather._download_image", return_value=None),
            patch("src.evidence.gather.write_json"),
        ):
            def story_path_side_effect(story_id, filename):
                if filename == "story.json":
                    return tmp_path / "selected" / story_id / "story.json"
                if filename == "evidence":
                    return evidence_dir
                return tmp_path / "selected" / story_id / filename

            mock_story_path.side_effect = story_path_side_effect

            result = await gather_evidence(
                run_id="run-001",
                story_id="eu-sanctions-russia",
            )

        assert isinstance(result, VisualEvidenceManifest)
        # Empty URL item was skipped, no evidence captured
        assert len(result.evidence) == 0


# ---------------------------------------------------------------------------
# _download_image tests
# ---------------------------------------------------------------------------


class TestDownloadImage:
    async def test_happy_path_writes_file(self, tmp_path: Path) -> None:
        import respx
        import httpx
        from src.evidence.gather import _download_image

        output = tmp_path / "image.png"
        image_bytes = b"\x89PNG\r\n\x1a\n"  # PNG magic bytes

        with respx.mock:
            respx.get("https://cdn.example.com/photo.png").mock(
                return_value=httpx.Response(
                    200,
                    content=image_bytes,
                    headers={"content-type": "image/png"},
                )
            )
            result = await _download_image(
                "https://cdn.example.com/photo.png", output
            )

        assert result == output
        assert output.read_bytes() == image_bytes

    async def test_non_image_content_type_returns_none(self, tmp_path: Path) -> None:
        import respx
        import httpx
        from src.evidence.gather import _download_image

        output = tmp_path / "not_image.bin"

        with respx.mock:
            respx.get("https://example.com/data.bin").mock(
                return_value=httpx.Response(
                    200,
                    content=b"binary data",
                    headers={"content-type": "application/octet-stream"},
                )
            )
            result = await _download_image("https://example.com/data.bin", output)

        assert result is None

    async def test_http_error_returns_none(self, tmp_path: Path) -> None:
        import respx
        import httpx
        from src.evidence.gather import _download_image

        output = tmp_path / "image.png"

        with respx.mock:
            respx.get("https://example.com/missing.png").mock(
                return_value=httpx.Response(404)
            )
            result = await _download_image("https://example.com/missing.png", output)

        assert result is None

    async def test_network_error_returns_none(self, tmp_path: Path) -> None:
        import respx
        import httpx
        from src.evidence.gather import _download_image

        output = tmp_path / "image.png"

        with respx.mock:
            respx.get("https://example.com/timeout.png").mock(
                side_effect=httpx.ConnectError("connection refused")
            )
            result = await _download_image("https://example.com/timeout.png", output)

        assert result is None

    async def test_image_url_extension_overrides_content_type(
        self, tmp_path: Path
    ) -> None:
        """URLs ending in .jpg/.png are accepted even with missing content-type."""
        import respx
        import httpx
        from src.evidence.gather import _download_image

        output = tmp_path / "photo.jpg"

        with respx.mock:
            respx.get("https://cdn.example.com/photo.jpg").mock(
                return_value=httpx.Response(
                    200,
                    content=b"JPEG data",
                    headers={"content-type": ""},
                )
            )
            result = await _download_image(
                "https://cdn.example.com/photo.jpg", output
            )

        assert result == output
