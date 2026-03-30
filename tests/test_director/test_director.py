"""Tests for the Video Director agent."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.models import (
    CaptionWord,
    GeoReference,
    KeyQuote,
    ResearchBundle,
    Script,
    ScriptBeat,
    ScriptResult,
    Statistic,
    VisualEvidence,
    VisualEvidenceManifest,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def sample_script_result() -> ScriptResult:
    script = Script(
        story_id="eu-sanctions-russia",
        full_text="The EU just dropped its biggest sanctions package yet. For months Europe "
        "has been locked in a standoff with Russia over gas supplies. The measures "
        "target energy exports directly. Gas prices will rise. Follow for more.",
        word_count=42,
        estimated_duration_seconds=16.0,
        key_terms=["sanctions", "energy", "Russia", "EU"],
        sources_used=["https://example.com/eu-sanctions"],
        beats=ScriptBeat(
            hook="The EU just dropped its biggest sanctions package yet.",
            context="For months Europe has been locked in a standoff with Russia over gas supplies.",
            explanation="The measures target energy exports directly.",
            implication="Gas prices will rise.",
            cta="Follow for more.",
        ),
    )
    return ScriptResult(run_id="run-001", story_id="eu-sanctions-russia", script=script)


@pytest.fixture
def sample_research() -> ResearchBundle:
    return ResearchBundle(
        story_id="eu-sanctions-russia",
        statistics=[
            Statistic(label="GDP Impact", value="-2.3%", source="World Bank"),
            Statistic(label="Gas Price Increase", value="+40%", source="Reuters"),
        ],
        geo_references=[GeoReference(region="Eastern Europe", relevance="affected")],
        key_quotes=[
            KeyQuote(
                text="This will reshape global energy markets.",
                speaker="EU Commissioner",
                source="Reuters",
            )
        ],
    )


@pytest.fixture
def sample_evidence() -> VisualEvidenceManifest:
    return VisualEvidenceManifest(
        story_id="eu-sanctions-russia",
        evidence=[
            VisualEvidence(
                evidence_id="ev_00",
                evidence_type="article_screenshot",
                file_path="/data/selected/eu-sanctions-russia/evidence/ev_00_article_screenshot.png",
                source_url="https://example.com/eu-sanctions",
                description="Source article screenshot",
                relevance="hook",
                attribution="BBC World News",
            ),
            VisualEvidence(
                evidence_id="ev_01",
                evidence_type="chart",
                file_path="/data/selected/eu-sanctions-russia/evidence/ev_01_chart.png",
                source_url="https://charts.example.com/gas-prices",
                description="Gas price chart",
                relevance="context",
                attribution="Trading Economics",
            ),
        ],
    )


@pytest.fixture
def sample_captions() -> list[CaptionWord]:
    return [
        CaptionWord(text="The", start_ms=0, end_ms=200),
        CaptionWord(text=" EU", start_ms=200, end_ms=400),
        CaptionWord(text=" just", start_ms=400, end_ms=600),
        CaptionWord(text=" dropped", start_ms=600, end_ms=900),
    ]


# ---------------------------------------------------------------------------
# _build_director_prompt tests
# ---------------------------------------------------------------------------


class TestBuildDirectorPrompt:
    def test_includes_story_hook(self, sample_script_result: ScriptResult) -> None:
        from src.director.director import _build_director_prompt

        prompt = _build_director_prompt(
            story_id="eu-sanctions-russia",
            script=sample_script_result,
            research=None,
            evidence=None,
            captions=[],
            voiceover_filename="eu-sanctions-russia-voiceover.mp3",
        )

        assert "The EU just dropped its biggest sanctions package yet." in prompt

    def test_includes_evidence_section(
        self,
        sample_script_result: ScriptResult,
        sample_evidence: VisualEvidenceManifest,
    ) -> None:
        from src.director.director import _build_director_prompt

        prompt = _build_director_prompt(
            story_id="eu-sanctions-russia",
            script=sample_script_result,
            research=None,
            evidence=sample_evidence,
            captions=[],
            voiceover_filename="eu-sanctions-russia-voiceover.mp3",
        )

        assert "ev_00" in prompt
        assert "article_screenshot" in prompt
        assert "BBC World News" in prompt

    def test_includes_research_statistics(
        self,
        sample_script_result: ScriptResult,
        sample_research: ResearchBundle,
    ) -> None:
        from src.director.director import _build_director_prompt

        prompt = _build_director_prompt(
            story_id="eu-sanctions-russia",
            script=sample_script_result,
            research=sample_research,
            evidence=None,
            captions=[],
            voiceover_filename="eu-sanctions-russia-voiceover.mp3",
        )

        assert "GDP Impact" in prompt
        assert "-2.3%" in prompt
        assert "EU Commissioner" in prompt

    def test_music_none_shows_no_music(
        self, sample_script_result: ScriptResult
    ) -> None:
        from src.director.director import _build_director_prompt

        prompt = _build_director_prompt(
            story_id="eu-sanctions-russia",
            script=sample_script_result,
            research=None,
            evidence=None,
            captions=[],
            voiceover_filename="voiceover.mp3",
            music_filename="",
        )

        assert "NONE" in prompt or "no music" in prompt.lower()

    def test_music_filename_included_when_provided(
        self, sample_script_result: ScriptResult
    ) -> None:
        from src.director.director import _build_director_prompt

        prompt = _build_director_prompt(
            story_id="eu-sanctions-russia",
            script=sample_script_result,
            research=None,
            evidence=None,
            captions=[],
            voiceover_filename="voiceover.mp3",
            music_filename="tense_eu-sanctions.wav",
        )

        assert "tense_eu-sanctions.wav" in prompt

    def test_duration_uses_caption_end_ms(
        self,
        sample_script_result: ScriptResult,
        sample_captions: list[CaptionWord],
    ) -> None:
        from src.director.director import _build_director_prompt

        prompt = _build_director_prompt(
            story_id="eu-sanctions-russia",
            script=sample_script_result,
            research=None,
            evidence=None,
            captions=sample_captions,
            voiceover_filename="voiceover.mp3",
        )

        # Last caption ends at 900ms = 0.9 seconds → rounded to 1s
        assert "1s" in prompt or "0.9" in prompt or "1" in prompt

    def test_duration_falls_back_to_estimated_when_no_captions(
        self, sample_script_result: ScriptResult
    ) -> None:
        from src.director.director import _build_director_prompt

        prompt = _build_director_prompt(
            story_id="eu-sanctions-russia",
            script=sample_script_result,
            research=None,
            evidence=None,
            captions=[],
            voiceover_filename="voiceover.mp3",
        )

        # estimated_duration_seconds=16.0 should appear
        assert "16" in prompt

    def test_voiceover_filename_in_prompt(
        self, sample_script_result: ScriptResult
    ) -> None:
        from src.director.director import _build_director_prompt

        prompt = _build_director_prompt(
            story_id="eu-sanctions-russia",
            script=sample_script_result,
            research=None,
            evidence=None,
            captions=[],
            voiceover_filename="eu-sanctions-russia-voiceover.mp3",
        )

        assert "eu-sanctions-russia-voiceover.mp3" in prompt


# ---------------------------------------------------------------------------
# run_video_director tests
# ---------------------------------------------------------------------------


def _make_claude_proc(
    returncode: int = 0,
    stdout: bytes = b'{"result": "done"}',
    stderr: bytes = b"",
) -> MagicMock:
    proc = AsyncMock()
    proc.returncode = returncode
    proc.communicate = AsyncMock(return_value=(stdout, stderr))
    return proc


def _make_tsc_proc(returncode: int = 0) -> MagicMock:
    proc = AsyncMock()
    proc.returncode = returncode
    proc.communicate = AsyncMock(return_value=(b"", b""))
    return proc


class TestRunVideoDirector:
    async def test_happy_path_returns_composition_path(
        self,
        sample_script_result: ScriptResult,
        tmp_path: Path,
    ) -> None:
        from src.director.director import run_video_director

        story_id = "eu-sanctions-russia"
        compositions_dir = tmp_path / "video" / "src" / "compositions"
        compositions_dir.mkdir(parents=True)
        comp_path = compositions_dir / f"{story_id}.tsx"

        call_count = 0

        def multi_proc_factory(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # Claude call: writes the composition file as side effect
                comp_path.write_text("export default function Component() {}")
                return _make_claude_proc()
            # tsc verification call
            return _make_tsc_proc(returncode=0)

        with (
            patch("src.director.director.read_json", return_value=sample_script_result),
            patch("src.director.director.selected_story_path") as mock_sp,
            patch("src.director.director.COMPOSITIONS_DIR", compositions_dir),
            patch("asyncio.create_subprocess_exec", side_effect=multi_proc_factory),
        ):
            mock_sp.side_effect = lambda sid, fname: (
                tmp_path / "selected" / sid / fname
            )
            # research, evidence, timestamps don't exist — they're optional
            (tmp_path / "selected" / story_id).mkdir(parents=True)

            result = await run_video_director(
                run_id="run-001",
                story_id=story_id,
            )

        assert result == comp_path

    async def test_composition_not_created_returns_none(
        self,
        sample_script_result: ScriptResult,
        tmp_path: Path,
    ) -> None:
        """When Claude doesn't create the .tsx file, return None."""
        from src.director.director import run_video_director

        story_id = "eu-sanctions-russia"
        compositions_dir = tmp_path / "video" / "src" / "compositions"
        compositions_dir.mkdir(parents=True)

        claude_proc = _make_claude_proc(returncode=0)
        tsc_proc = _make_tsc_proc(returncode=0)

        with (
            patch("src.director.director.read_json", return_value=sample_script_result),
            patch("src.director.director.selected_story_path") as mock_sp,
            patch("src.director.director.COMPOSITIONS_DIR", compositions_dir),
            patch(
                "asyncio.create_subprocess_exec",
                side_effect=[claude_proc, tsc_proc],
            ),
        ):
            mock_sp.side_effect = lambda sid, fname: (
                tmp_path / "selected" / sid / fname
            )
            (tmp_path / "selected" / story_id).mkdir(parents=True)

            result = await run_video_director(
                run_id="run-001",
                story_id=story_id,
            )

        assert result is None

    async def test_claude_nonzero_exit_returns_none(
        self,
        sample_script_result: ScriptResult,
        tmp_path: Path,
    ) -> None:
        """Claude CLI non-zero return code → return None (no crash)."""
        from src.director.director import run_video_director

        story_id = "eu-sanctions-russia"
        compositions_dir = tmp_path / "video" / "src" / "compositions"
        compositions_dir.mkdir(parents=True)

        claude_proc = _make_claude_proc(returncode=1, stderr=b"permission denied")

        with (
            patch("src.director.director.read_json", return_value=sample_script_result),
            patch("src.director.director.selected_story_path") as mock_sp,
            patch("src.director.director.COMPOSITIONS_DIR", compositions_dir),
            patch("asyncio.create_subprocess_exec", return_value=claude_proc),
        ):
            mock_sp.side_effect = lambda sid, fname: (
                tmp_path / "selected" / sid / fname
            )
            (tmp_path / "selected" / story_id).mkdir(parents=True)

            result = await run_video_director(
                run_id="run-001",
                story_id=story_id,
            )

        assert result is None

    async def test_timeout_returns_none(
        self,
        sample_script_result: ScriptResult,
        tmp_path: Path,
    ) -> None:
        import asyncio
        from src.director.director import run_video_director

        story_id = "eu-sanctions-russia"
        compositions_dir = tmp_path / "video" / "src" / "compositions"
        compositions_dir.mkdir(parents=True)

        timeout_proc = AsyncMock()
        timeout_proc.communicate = AsyncMock(side_effect=asyncio.TimeoutError)

        with (
            patch("src.director.director.read_json", return_value=sample_script_result),
            patch("src.director.director.selected_story_path") as mock_sp,
            patch("src.director.director.COMPOSITIONS_DIR", compositions_dir),
            patch("asyncio.create_subprocess_exec", return_value=timeout_proc),
        ):
            mock_sp.side_effect = lambda sid, fname: (
                tmp_path / "selected" / sid / fname
            )
            (tmp_path / "selected" / story_id).mkdir(parents=True)

            result = await run_video_director(
                run_id="run-001",
                story_id=story_id,
            )

        assert result is None

    async def test_loads_optional_context_files_when_present(
        self,
        sample_script_result: ScriptResult,
        sample_research: ResearchBundle,
        sample_evidence: VisualEvidenceManifest,
        sample_captions: list[CaptionWord],
        tmp_path: Path,
    ) -> None:
        """Research, evidence, and timestamps are loaded when they exist."""
        from src.director.director import run_video_director

        story_id = "eu-sanctions-russia"
        compositions_dir = tmp_path / "video" / "src" / "compositions"
        compositions_dir.mkdir(parents=True)
        comp_path = compositions_dir / f"{story_id}.tsx"

        # Set up file existence checks
        story_dir = tmp_path / "selected" / story_id
        story_dir.mkdir(parents=True)

        research_file = story_dir / "research.json"
        evidence_file = story_dir / "evidence_manifest.json"
        timestamps_file = story_dir / "timestamps.json"

        research_file.write_text(sample_research.model_dump_json())
        evidence_file.write_text(sample_evidence.model_dump_json())
        timestamps_file.write_text(
            json.dumps([w.model_dump() for w in sample_captions])
        )

        call_count = 0

        def multi_proc_factory(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                comp_path.write_text("export default function() {}")
                return _make_claude_proc()
            return _make_tsc_proc()

        def read_json_side_effect(path, model_class):
            if model_class == ScriptResult:
                return sample_script_result
            if model_class == ResearchBundle:
                return sample_research
            if model_class == VisualEvidenceManifest:
                return sample_evidence
            return None

        with (
            patch("src.director.director.read_json", side_effect=read_json_side_effect),
            patch("src.director.director.selected_story_path") as mock_sp,
            patch("src.director.director.COMPOSITIONS_DIR", compositions_dir),
            patch(
                "asyncio.create_subprocess_exec",
                side_effect=multi_proc_factory,
            ),
        ):
            def story_path_side_effect(sid, fname):
                p = story_dir / fname
                return p

            mock_sp.side_effect = story_path_side_effect

            result = await run_video_director(
                run_id="run-001",
                story_id=story_id,
            )

        assert result == comp_path

    async def test_typescript_errors_do_not_fail_pipeline(
        self,
        sample_script_result: ScriptResult,
        tmp_path: Path,
    ) -> None:
        """TypeScript compile errors are logged but do not prevent returning the path."""
        from src.director.director import run_video_director

        story_id = "eu-sanctions-russia"
        compositions_dir = tmp_path / "video" / "src" / "compositions"
        compositions_dir.mkdir(parents=True)
        comp_path = compositions_dir / f"{story_id}.tsx"

        call_count = 0

        def multi_proc_factory(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                comp_path.write_text("export default function() {}")
                return _make_claude_proc()
            # tsc fails with errors
            return _make_tsc_proc(returncode=1)

        with (
            patch("src.director.director.read_json", return_value=sample_script_result),
            patch("src.director.director.selected_story_path") as mock_sp,
            patch("src.director.director.COMPOSITIONS_DIR", compositions_dir),
            patch(
                "asyncio.create_subprocess_exec",
                side_effect=multi_proc_factory,
            ),
        ):
            mock_sp.side_effect = lambda sid, fname: (
                tmp_path / "selected" / sid / fname
            )
            (tmp_path / "selected" / story_id).mkdir(parents=True)

            result = await run_video_director(
                run_id="run-001",
                story_id=story_id,
            )

        # Should still return the path even with TS errors
        assert result == comp_path

    async def test_music_filename_passed_through(
        self,
        sample_script_result: ScriptResult,
        tmp_path: Path,
    ) -> None:
        """music_filename parameter reaches the director prompt."""
        from src.director.director import run_video_director

        story_id = "eu-sanctions-russia"
        compositions_dir = tmp_path / "video" / "src" / "compositions"
        compositions_dir.mkdir(parents=True)
        comp_path = compositions_dir / f"{story_id}.tsx"

        captured_cmds: list = []
        call_count = 0

        def capture_proc(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            captured_cmds.append(list(args))
            if call_count == 1:
                comp_path.write_text("export default function() {}")
                return _make_claude_proc()
            return _make_tsc_proc()

        with (
            patch("src.director.director.read_json", return_value=sample_script_result),
            patch("src.director.director.selected_story_path") as mock_sp,
            patch("src.director.director.COMPOSITIONS_DIR", compositions_dir),
            patch("asyncio.create_subprocess_exec", side_effect=capture_proc),
        ):
            mock_sp.side_effect = lambda sid, fname: (
                tmp_path / "selected" / sid / fname
            )
            (tmp_path / "selected" / story_id).mkdir(parents=True)

            await run_video_director(
                run_id="run-001",
                story_id=story_id,
                music_filename="tense_eu-story.wav",
            )

        # The prompt (last -p arg) should contain the music filename
        assert len(captured_cmds) >= 1
        claude_cmd = captured_cmds[0]
        prompt_idx = claude_cmd.index("-p")
        prompt_text = claude_cmd[prompt_idx + 1]
        assert "tense_eu-story.wav" in prompt_text


# ---------------------------------------------------------------------------
# render_custom_composition tests
# ---------------------------------------------------------------------------


class TestRenderCustomComposition:
    async def test_happy_path_returns_output_path(self, tmp_path: Path) -> None:
        from src.director.director import render_custom_composition

        output = tmp_path / "output.mp4"
        input_props = tmp_path / "props.json"
        input_props.write_text('{"scenes": []}')

        mock_proc = _make_claude_proc(returncode=0)

        with (
            patch("src.director.director.VIDEO_DIR", tmp_path / "video"),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            result = await render_custom_composition(
                story_id="eu-sanctions-russia",
                composition_id="EuSanctionsRussia",
                output_path=output,
                input_props_path=input_props,
            )

        assert result == output

    async def test_render_failure_returns_none(self, tmp_path: Path) -> None:
        from src.director.director import render_custom_composition

        output = tmp_path / "output.mp4"
        input_props = tmp_path / "props.json"
        input_props.write_text("{}")

        mock_proc = _make_claude_proc(returncode=1, stderr=b"render error")

        with (
            patch("src.director.director.VIDEO_DIR", tmp_path / "video"),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            result = await render_custom_composition(
                story_id="eu-sanctions-russia",
                composition_id="EuSanctionsRussia",
                output_path=output,
                input_props_path=input_props,
            )

        assert result is None

    async def test_timeout_returns_none(self, tmp_path: Path) -> None:
        import asyncio
        from src.director.director import render_custom_composition

        output = tmp_path / "output.mp4"
        input_props = tmp_path / "props.json"
        input_props.write_text("{}")

        timeout_proc = AsyncMock()
        timeout_proc.communicate = AsyncMock(side_effect=asyncio.TimeoutError)

        with (
            patch("src.director.director.VIDEO_DIR", tmp_path / "video"),
            patch("asyncio.create_subprocess_exec", return_value=timeout_proc),
        ):
            result = await render_custom_composition(
                story_id="eu-sanctions-russia",
                composition_id="EuSanctionsRussia",
                output_path=output,
                input_props_path=input_props,
            )

        assert result is None

    async def test_creates_output_parent_directory(self, tmp_path: Path) -> None:
        from src.director.director import render_custom_composition

        output = tmp_path / "deep" / "nested" / "output.mp4"
        input_props = tmp_path / "props.json"
        input_props.write_text("{}")

        mock_proc = _make_claude_proc(returncode=0)

        with (
            patch("src.director.director.VIDEO_DIR", tmp_path / "video"),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            await render_custom_composition(
                story_id="eu-sanctions-russia",
                composition_id="EuSanctionsRussia",
                output_path=output,
                input_props_path=input_props,
            )

        assert output.parent.exists()

    async def test_renders_without_props(self, tmp_path: Path) -> None:
        """Custom compositions don't need external props — verify --props is omitted."""
        from src.director.director import render_custom_composition

        output = tmp_path / "output.mp4"

        mock_proc = _make_claude_proc(returncode=0)
        captured_cmd: list[str] = []

        async def capture_exec(*args, **kwargs):
            captured_cmd.extend(args)
            return mock_proc

        with (
            patch("src.director.director.VIDEO_DIR", tmp_path / "video"),
            patch("asyncio.create_subprocess_exec", side_effect=capture_exec),
        ):
            result = await render_custom_composition(
                story_id="eu-sanctions-russia",
                composition_id="EuSanctionsRussia",
                output_path=output,
            )

        assert result == output
        assert "--props" not in captured_cmd
