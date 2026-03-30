"""Tests for background music generation via ACE-Step."""

from __future__ import annotations

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_process(returncode: int = 0, stdout: bytes = b"", stderr: bytes = b"") -> MagicMock:
    proc = AsyncMock()
    proc.returncode = returncode
    proc.communicate = AsyncMock(return_value=(stdout, stderr))
    return proc


# ---------------------------------------------------------------------------
# _detect_mood tests
# ---------------------------------------------------------------------------


class TestDetectMood:
    def test_war_keywords_return_tense(self) -> None:
        from src.assets.music import _detect_mood

        assert _detect_mood("Military attack kills civilians in war zone") == "tense"

    def test_breaking_keywords_return_urgent(self) -> None:
        from src.assets.music import _detect_mood

        assert _detect_mood("Breaking: stock market crash sends prices surging") == "urgent"

    def test_peace_keywords_return_hopeful(self) -> None:
        from src.assets.music import _detect_mood

        assert _detect_mood("Peace deal reached, agreement brings hope to recover") == "hopeful"

    def test_dramatic_keywords_return_dramatic(self) -> None:
        from src.assets.music import _detect_mood

        assert _detect_mood("Dramatic historic escalation of unprecedented scale") == "dramatic"

    def test_analysis_keywords_return_calm(self) -> None:
        from src.assets.music import _detect_mood

        assert _detect_mood("Analysis: context and background explain the situation") == "calm"

    def test_neutral_fallback(self) -> None:
        from src.assets.music import _detect_mood

        assert _detect_mood("A routine political briefing was held today.") == "neutral"

    def test_empty_string_returns_neutral(self) -> None:
        from src.assets.music import _detect_mood

        assert _detect_mood("") == "neutral"

    def test_case_insensitive_matching(self) -> None:
        from src.assets.music import _detect_mood

        # "WAR" uppercase should still match tense
        assert _detect_mood("WAR breaks out in the region") == "tense"


# ---------------------------------------------------------------------------
# generate_music_track tests
# ---------------------------------------------------------------------------


class TestGenerateMusicTrack:
    async def test_acestep_not_installed_returns_none(self, tmp_path: Path) -> None:
        from src.assets.music import generate_music_track

        output = tmp_path / "track.wav"

        # ACESTEP_PYTHON does not exist → function returns None early
        with patch("src.assets.music.ACESTEP_PYTHON", Path("/nonexistent/python")):
            result = await generate_music_track("some prompt", output)

        assert result is None

    async def test_happy_path_returns_output_path(self, tmp_path: Path) -> None:
        from src.assets.music import generate_music_track

        output = tmp_path / "track.wav"
        success_output = f"MUSIC_OK:{output}\n".encode()
        mock_proc = _make_process(stdout=success_output)

        fake_python = MagicMock(spec=Path)
        fake_python.exists.return_value = True
        fake_python.__str__ = lambda self: "/fake/python"

        with (
            patch("src.assets.music.ACESTEP_PYTHON", fake_python),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            result = await generate_music_track("ambient news music", output)

        assert result == output

    async def test_music_fail_marker_returns_none(self, tmp_path: Path) -> None:
        from src.assets.music import generate_music_track

        output = tmp_path / "track.wav"
        fail_output = b"MUSIC_FAIL:no result\n"
        mock_proc = _make_process(stdout=fail_output)

        fake_python = MagicMock(spec=Path)
        fake_python.exists.return_value = True
        fake_python.__str__ = lambda self: "/fake/python"

        with (
            patch("src.assets.music.ACESTEP_PYTHON", fake_python),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            result = await generate_music_track("ambient news music", output)

        assert result is None

    async def test_timeout_returns_none(self, tmp_path: Path) -> None:
        from src.assets.music import generate_music_track

        output = tmp_path / "track.wav"

        mock_proc = AsyncMock()
        mock_proc.communicate = AsyncMock(side_effect=asyncio.TimeoutError)

        fake_python = MagicMock(spec=Path)
        fake_python.exists.return_value = True
        fake_python.__str__ = lambda self: "/fake/python"

        with (
            patch("src.assets.music.ACESTEP_PYTHON", fake_python),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            result = await generate_music_track("ambient news music", output)

        assert result is None

    async def test_subprocess_exception_returns_none(self, tmp_path: Path) -> None:
        from src.assets.music import generate_music_track

        output = tmp_path / "track.wav"

        fake_python = MagicMock(spec=Path)
        fake_python.exists.return_value = True
        fake_python.__str__ = lambda self: "/fake/python"

        with (
            patch("src.assets.music.ACESTEP_PYTHON", fake_python),
            patch(
                "asyncio.create_subprocess_exec",
                side_effect=OSError("cannot fork"),
            ),
        ):
            result = await generate_music_track("ambient news music", output)

        assert result is None

    async def test_creates_parent_directory(self, tmp_path: Path) -> None:
        from src.assets.music import generate_music_track

        nested_output = tmp_path / "subdir" / "track.wav"
        success_output = f"MUSIC_OK:{nested_output}\n".encode()
        mock_proc = _make_process(stdout=success_output)

        fake_python = MagicMock(spec=Path)
        fake_python.exists.return_value = True
        fake_python.__str__ = lambda self: "/fake/python"

        with (
            patch("src.assets.music.ACESTEP_PYTHON", fake_python),
            patch("asyncio.create_subprocess_exec", return_value=mock_proc),
        ):
            result = await generate_music_track("ambient", nested_output)

        # Parent directory should exist
        assert nested_output.parent.exists()


# ---------------------------------------------------------------------------
# get_or_generate_music tests
# ---------------------------------------------------------------------------


class TestGetOrGenerateMusic:
    async def test_returns_existing_library_track(self, tmp_path: Path) -> None:
        from src.assets.music import get_or_generate_music

        # Place a "tense" track in the fake music library
        music_lib = tmp_path / "music"
        music_lib.mkdir()
        existing_track = music_lib / "tense_abc123.wav"
        existing_track.write_bytes(b"fake-wav")

        with patch("src.assets.music.MUSIC_LIBRARY", music_lib):
            result = await get_or_generate_music(
                "military attack war zone",
                "story-001",
                output_dir=tmp_path,
            )

        assert result == existing_track

    async def test_generates_new_track_when_library_empty(
        self, tmp_path: Path
    ) -> None:
        from src.assets.music import get_or_generate_music

        music_lib = tmp_path / "music"
        music_lib.mkdir()  # Empty — no existing tracks

        generated = music_lib / "neutral_story-001.wav"
        mock_generate = AsyncMock(return_value=generated)

        with (
            patch("src.assets.music.MUSIC_LIBRARY", music_lib),
            patch("src.assets.music.generate_music_track", mock_generate),
        ):
            result = await get_or_generate_music(
                "routine political briefing today",
                "story-001",
                output_dir=tmp_path,
            )

        assert result == generated
        mock_generate.assert_called_once()
        # Check prompt came from MOOD_PRESETS["neutral"]
        call_args = mock_generate.call_args
        assert "neutral" in call_args[0][0].lower() or "news" in call_args[0][0].lower()

    async def test_generates_correct_mood_track(self, tmp_path: Path) -> None:
        from src.assets.music import get_or_generate_music, MOOD_PRESETS

        music_lib = tmp_path / "music"
        music_lib.mkdir()

        mock_generate = AsyncMock(return_value=None)

        with (
            patch("src.assets.music.MUSIC_LIBRARY", music_lib),
            patch("src.assets.music.generate_music_track", mock_generate),
        ):
            await get_or_generate_music(
                "breaking emergency record crash",
                "story-002",
                output_dir=tmp_path,
            )

        call_args = mock_generate.call_args
        assert call_args[0][0] == MOOD_PRESETS["urgent"]

    async def test_returns_none_when_generation_fails(self, tmp_path: Path) -> None:
        from src.assets.music import get_or_generate_music

        music_lib = tmp_path / "music"
        music_lib.mkdir()

        mock_generate = AsyncMock(return_value=None)

        with (
            patch("src.assets.music.MUSIC_LIBRARY", music_lib),
            patch("src.assets.music.generate_music_track", mock_generate),
        ):
            result = await get_or_generate_music(
                "simple news story",
                "story-fail",
                output_dir=tmp_path,
            )

        assert result is None

    async def test_story_id_truncated_in_filename(self, tmp_path: Path) -> None:
        """Output filename uses only the first 20 chars of story_id."""
        from src.assets.music import get_or_generate_music

        music_lib = tmp_path / "music"
        music_lib.mkdir()

        captured_calls: list = []

        async def mock_generate(prompt, path, **kwargs):
            captured_calls.append(path)
            return path

        with (
            patch("src.assets.music.MUSIC_LIBRARY", music_lib),
            patch("src.assets.music.generate_music_track", side_effect=mock_generate),
        ):
            await get_or_generate_music(
                "something random",
                "a-very-long-story-id-that-exceeds-twenty-chars",
                output_dir=tmp_path,
            )

        assert len(captured_calls) == 1
        filename = captured_calls[0].name
        # mood prefix + underscore + first 20 chars of story_id
        story_part = filename.split("_", 1)[1].replace(".wav", "")
        assert len(story_part) <= 20

    async def test_uses_first_existing_track_not_all(self, tmp_path: Path) -> None:
        """When multiple tracks exist for a mood, only the first one is used."""
        from src.assets.music import get_or_generate_music

        music_lib = tmp_path / "music"
        music_lib.mkdir()
        (music_lib / "tense_aaa.wav").write_bytes(b"track1")
        (music_lib / "tense_bbb.wav").write_bytes(b"track2")

        mock_generate = AsyncMock(return_value=None)

        with (
            patch("src.assets.music.MUSIC_LIBRARY", music_lib),
            patch("src.assets.music.generate_music_track", mock_generate),
        ):
            result = await get_or_generate_music(
                "war attack military",
                "story-multi",
                output_dir=tmp_path,
            )

        # Should return one of the existing tracks without calling generate
        assert result is not None
        assert result.suffix == ".wav"
        mock_generate.assert_not_called()
