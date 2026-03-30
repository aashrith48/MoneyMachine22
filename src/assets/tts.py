"""Edge-TTS voiceover generation.

Generates MP3 voiceover from script text using Microsoft Edge TTS (free).
Phase-gated: uses lazy import to avoid ModuleNotFoundError in Phase 1.
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


async def generate_voiceover(
    script_text: str,
    output_path: Path,
    voice: str = "en-US-AndrewMultilingualNeural",
) -> Path | None:
    """Generate TTS voiceover MP3 from script text.

    Returns output path on success, None on failure.
    TTS must run BEFORE scene planning (pipeline ordering rule).
    """
    try:
        # Lazy import — edge-tts is phase2 optional dependency
        import edge_tts
    except ImportError:
        logger.error(
            "edge-tts not installed. Install with: uv sync --extra phase2"
        )
        return None

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)

        communicate = edge_tts.Communicate(script_text, voice)
        await communicate.save(str(output_path))

        logger.info(
            "Voiceover generated",
            extra={"output": str(output_path), "voice": voice},
        )
        return output_path

    except Exception as e:
        logger.error(
            "TTS generation failed",
            extra={"error": str(e)},
        )
        return None
