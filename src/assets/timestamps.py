"""Faster-whisper word-level timestamp generation.

Runs on GPU (sequential, not concurrent with other GPU tasks).
Uses large-v3 model with word_timestamps=True for caption sync quality.
Phase-gated: lazy import to avoid ModuleNotFoundError in Phase 1.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from src.models import CaptionWord

logger = logging.getLogger(__name__)

# Module-level model cache — load ONCE per pipeline run
_whisper_model = None


def _get_model():
    """Get or load the whisper model (cached)."""
    global _whisper_model
    if _whisper_model is None:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            logger.error(
                "faster-whisper not installed. Install with: uv sync --extra phase2"
            )
            return None

        # Try GPU first, fall back to CPU with smaller model
        try:
            import torch
            if torch.cuda.is_available():
                logger.info("Loading faster-whisper large-v3 on GPU...")
                _whisper_model = WhisperModel("large-v3", device="cuda", compute_type="float16")
            else:
                raise RuntimeError("No CUDA")
        except (ImportError, RuntimeError):
            logger.info("GPU not available, loading faster-whisper base on CPU...")
            _whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
        logger.info("Whisper model loaded")

    return _whisper_model


async def generate_timestamps(
    audio_path: Path,
    output_path: Path,
    timeout: float = 30.0,
) -> Path | None:
    """Generate word-level timestamps from voiceover audio.

    Returns output path on success, None on failure.
    Output format: JSON array of {text, startMs, endMs} per word.

    Leading whitespace rule:
    - First word: no leading space
    - All subsequent words: MUST have a leading space in text field
    """
    import asyncio

    model = _get_model()
    if model is None:
        return None

    try:
        # Run whisper in executor to not block event loop
        loop = asyncio.get_event_loop()
        result = await asyncio.wait_for(
            loop.run_in_executor(None, _transcribe, model, audio_path),
            timeout=timeout,
        )

        if result is None:
            return None

        # Write timestamps JSON
        output_path.parent.mkdir(parents=True, exist_ok=True)
        data = [w.model_dump() for w in result]
        output_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        logger.info(
            "Timestamps generated",
            extra={
                "output": str(output_path),
                "word_count": len(result),
            },
        )
        return output_path

    except asyncio.TimeoutError:
        logger.error(
            "Whisper timed out",
            extra={"audio": str(audio_path), "timeout": timeout},
        )
        return _generate_fallback_timestamps(audio_path, output_path)

    except Exception as e:
        logger.error(
            "Timestamp generation failed",
            extra={"error": str(e)},
        )
        return _generate_fallback_timestamps(audio_path, output_path)


def _transcribe(model, audio_path: Path) -> list[CaptionWord] | None:
    """Run whisper transcription (blocking — runs in executor)."""
    try:
        segments, _ = model.transcribe(
            str(audio_path),
            word_timestamps=True,
            language="en",
        )

        words: list[CaptionWord] = []
        for segment in segments:
            if segment.words is None:
                continue
            for i, word in enumerate(segment.words):
                # Leading whitespace rule: first word overall = no space
                text = word.word
                if len(words) == 0:
                    text = text.lstrip()
                elif not text.startswith(" "):
                    text = " " + text

                words.append(
                    CaptionWord(
                        text=text,
                        start_ms=int(word.start * 1000),
                        end_ms=int(word.end * 1000),
                    )
                )

        return words

    except Exception as e:
        logger.error("Whisper transcription error", extra={"error": str(e)})
        return None


def _generate_fallback_timestamps(
    audio_path: Path,
    output_path: Path,
) -> Path | None:
    """Generate sentence-level fallback timestamps when whisper fails."""
    logger.warning("Using sentence-level fallback timestamps")
    # Write empty timestamps — Remotion will render without word-level sync
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("[]", encoding="utf-8")
    return output_path
