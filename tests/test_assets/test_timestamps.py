"""Tests for faster-whisper word-level timestamp generation."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.models import CaptionWord


# ---------------------------------------------------------------------------
# Helpers to build fake whisper segment/word objects
# ---------------------------------------------------------------------------


def _make_word(word: str, start: float, end: float) -> MagicMock:
    w = MagicMock()
    w.word = word
    w.start = start
    w.end = end
    return w


def _make_segment(words: list) -> MagicMock:
    seg = MagicMock()
    seg.words = words
    return seg


def _make_mock_whisper_model(segments: list) -> MagicMock:
    model = MagicMock()
    model.transcribe.return_value = (iter(segments), MagicMock())
    return model


# ---------------------------------------------------------------------------
# Fixture: reset the module-level whisper model cache between tests
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def reset_whisper_cache():
    """Each test starts with a clean model cache."""
    import src.assets.timestamps as ts_module
    ts_module._whisper_model = None
    yield
    ts_module._whisper_model = None


# ---------------------------------------------------------------------------
# Happy-path tests
# ---------------------------------------------------------------------------


class TestGenerateTimestamps:
    async def test_happy_path_writes_json_and_returns_path(
        self, tmp_path: Path
    ) -> None:
        audio = tmp_path / "voiceover.mp3"
        audio.write_bytes(b"fake-audio")
        output = tmp_path / "timestamps.json"

        segments = [
            _make_segment(
                [
                    _make_word("Hello", 0.0, 0.5),
                    _make_word(" world", 0.5, 1.0),
                ]
            )
        ]
        mock_model = _make_mock_whisper_model(segments)

        with patch("src.assets.timestamps._get_model", return_value=mock_model):
            from src.assets.timestamps import generate_timestamps
            result = await generate_timestamps(audio, output)

        assert result == output
        assert output.exists()
        data = json.loads(output.read_text())
        assert len(data) == 2
        assert data[0]["text"] == "Hello"
        assert data[0]["start_ms"] == 0
        assert data[0]["end_ms"] == 500
        assert data[1]["text"] == " world"
        assert data[1]["start_ms"] == 500
        assert data[1]["end_ms"] == 1000

    async def test_leading_whitespace_rule_applied(self, tmp_path: Path) -> None:
        """First word must have no leading space; subsequent words get one."""
        audio = tmp_path / "voiceover.mp3"
        audio.write_bytes(b"fake-audio")
        output = tmp_path / "timestamps.json"

        # Whisper may return words with or without leading spaces
        segments = [
            _make_segment(
                [
                    _make_word(" The", 0.0, 0.3),   # has leading space — should be stripped
                    _make_word("EU", 0.3, 0.6),      # no leading space — should get one
                    _make_word(" imposed", 0.6, 1.0),
                ]
            )
        ]
        mock_model = _make_mock_whisper_model(segments)

        with patch("src.assets.timestamps._get_model", return_value=mock_model):
            from src.assets.timestamps import generate_timestamps
            result = await generate_timestamps(audio, output)

        assert result == output
        data = json.loads(output.read_text())
        assert data[0]["text"] == "The"      # leading space stripped
        assert data[1]["text"] == " EU"      # leading space added
        assert data[2]["text"] == " imposed" # leading space preserved

    async def test_creates_parent_directory(self, tmp_path: Path) -> None:
        audio = tmp_path / "voiceover.mp3"
        audio.write_bytes(b"fake-audio")
        nested = tmp_path / "deep" / "nested" / "timestamps.json"

        segments = [_make_segment([_make_word("Test", 0.0, 0.5)])]
        mock_model = _make_mock_whisper_model(segments)

        with patch("src.assets.timestamps._get_model", return_value=mock_model):
            from src.assets.timestamps import generate_timestamps
            result = await generate_timestamps(audio, nested)

        assert result == nested
        assert nested.exists()

    async def test_multiple_segments_merged(self, tmp_path: Path) -> None:
        """Words across multiple segments are merged into a flat list."""
        audio = tmp_path / "voiceover.mp3"
        audio.write_bytes(b"fake-audio")
        output = tmp_path / "timestamps.json"

        segments = [
            _make_segment([_make_word("First", 0.0, 0.4)]),
            _make_segment([_make_word(" second", 0.5, 0.9)]),
        ]
        mock_model = _make_mock_whisper_model(segments)

        with patch("src.assets.timestamps._get_model", return_value=mock_model):
            from src.assets.timestamps import generate_timestamps
            result = await generate_timestamps(audio, output)

        data = json.loads(output.read_text())
        assert len(data) == 2
        assert data[0]["text"] == "First"
        assert data[1]["text"] == " second"

    async def test_segment_with_none_words_skipped(self, tmp_path: Path) -> None:
        """Segments with words=None are skipped without crashing."""
        audio = tmp_path / "voiceover.mp3"
        audio.write_bytes(b"fake-audio")
        output = tmp_path / "timestamps.json"

        bad_segment = MagicMock()
        bad_segment.words = None
        good_segment = _make_segment([_make_word("OK", 1.0, 1.5)])

        mock_model = _make_mock_whisper_model([bad_segment, good_segment])

        with patch("src.assets.timestamps._get_model", return_value=mock_model):
            from src.assets.timestamps import generate_timestamps
            result = await generate_timestamps(audio, output)

        assert result == output
        data = json.loads(output.read_text())
        assert len(data) == 1
        assert data[0]["text"] == "OK"


# ---------------------------------------------------------------------------
# Error / fallback tests
# ---------------------------------------------------------------------------


class TestGenerateTimestampsFallback:
    async def test_model_none_returns_none(self, tmp_path: Path) -> None:
        """When the whisper model cannot be loaded, return None."""
        audio = tmp_path / "voiceover.mp3"
        audio.write_bytes(b"fake-audio")
        output = tmp_path / "timestamps.json"

        with patch("src.assets.timestamps._get_model", return_value=None):
            from src.assets.timestamps import generate_timestamps
            result = await generate_timestamps(audio, output)

        assert result is None

    async def test_timeout_produces_fallback_empty_json(self, tmp_path: Path) -> None:
        """A transcription timeout writes [] and returns the output path."""
        audio = tmp_path / "voiceover.mp3"
        audio.write_bytes(b"fake-audio")
        output = tmp_path / "timestamps.json"

        mock_model = MagicMock()

        async def _slow_transcribe(*_):
            await asyncio.sleep(999)

        with (
            patch("src.assets.timestamps._get_model", return_value=mock_model),
            patch(
                "src.assets.timestamps._transcribe",
                side_effect=asyncio.TimeoutError,
            ),
        ):
            from src.assets.timestamps import generate_timestamps
            result = await generate_timestamps(audio, output, timeout=0.001)

        assert result == output
        assert output.read_text().strip() == "[]"

    def test_generate_fallback_timestamps_writes_empty_array(
        self, tmp_path: Path
    ) -> None:
        """_generate_fallback_timestamps always writes [] and returns the path."""
        from src.assets.timestamps import _generate_fallback_timestamps

        audio = tmp_path / "voiceover.mp3"
        output = tmp_path / "sub" / "timestamps.json"

        result = _generate_fallback_timestamps(audio, output)

        assert result == output
        assert output.exists()
        assert output.read_text().strip() == "[]"

    async def test_transcribe_returns_none_gives_none(
        self, tmp_path: Path
    ) -> None:
        """When _transcribe returns None, generate_timestamps returns None (no fallback)."""
        audio = tmp_path / "voiceover.mp3"
        audio.write_bytes(b"fake-audio")
        output = tmp_path / "timestamps.json"

        mock_model = MagicMock()

        with (
            patch("src.assets.timestamps._get_model", return_value=mock_model),
            patch("src.assets.timestamps._transcribe", return_value=None),
        ):
            from src.assets.timestamps import generate_timestamps
            result = await generate_timestamps(audio, output)

        # _transcribe returning None causes early return of None (line 78-79)
        assert result is None


# ---------------------------------------------------------------------------
# Model loading tests
# ---------------------------------------------------------------------------


class TestGetModel:
    def test_get_model_returns_none_when_faster_whisper_missing(self) -> None:
        """ImportError from faster_whisper → _get_model returns None."""
        import src.assets.timestamps as ts_module

        ts_module._whisper_model = None
        # Setting faster_whisper to None in sys.modules causes ImportError on import
        with patch.dict(sys.modules, {"faster_whisper": None}):
            result = ts_module._get_model()

        assert result is None

    def test_get_model_caches_after_first_load(self) -> None:
        """Calling _get_model twice returns the same object (cached)."""
        import src.assets.timestamps as ts_module

        fake_model = MagicMock()
        ts_module._whisper_model = fake_model

        result = ts_module._get_model()
        assert result is fake_model


# ---------------------------------------------------------------------------
# _transcribe unit tests
# ---------------------------------------------------------------------------


class TestTranscribe:
    def test_transcribe_returns_caption_words(self, tmp_path: Path) -> None:
        from src.assets.timestamps import _transcribe

        audio = tmp_path / "audio.mp3"
        audio.write_bytes(b"data")

        segments = [
            _make_segment(
                [
                    _make_word("Hello", 0.0, 0.5),
                    _make_word(" world", 0.6, 1.0),
                ]
            )
        ]
        mock_model = _make_mock_whisper_model(segments)

        result = _transcribe(mock_model, audio)

        assert result is not None
        assert len(result) == 2
        assert isinstance(result[0], CaptionWord)
        assert result[0].text == "Hello"
        assert result[0].start_ms == 0
        assert result[0].end_ms == 500

    def test_transcribe_returns_none_on_exception(self, tmp_path: Path) -> None:
        from src.assets.timestamps import _transcribe

        audio = tmp_path / "audio.mp3"
        mock_model = MagicMock()
        mock_model.transcribe.side_effect = RuntimeError("whisper error")

        result = _transcribe(mock_model, audio)
        assert result is None

    def test_transcribe_empty_segments_returns_empty_list(
        self, tmp_path: Path
    ) -> None:
        from src.assets.timestamps import _transcribe

        audio = tmp_path / "audio.mp3"
        mock_model = _make_mock_whisper_model([])

        result = _transcribe(mock_model, audio)
        assert result == []
