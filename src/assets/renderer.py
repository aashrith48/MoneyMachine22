"""Remotion render trigger.

Invokes npx remotion render via subprocess to produce the final MP4.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from src.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

VIDEO_DIR = PROJECT_ROOT / "video"


async def render_video(
    story_id: str,
    input_props_path: Path,
    output_path: Path,
    concurrency: int = 4,
    timeout: float = 300.0,
) -> Path | None:
    """Render video using Remotion.

    Invokes npx remotion render with the input props JSON.
    Returns output path on success, None on failure.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "npx",
        "remotion",
        "render",
        "ExplainerVideo",
        str(output_path),
        "--props", str(input_props_path),
        "--concurrency", str(concurrency),
        "--pixel-format", "yuv420p",
        "--codec", "h264",
        "--crf", "18",
        "--audio-bitrate", "320K",
    ]

    logger.info(
        "Starting Remotion render",
        extra={
            "story_id": story_id,
            "output": str(output_path),
            "concurrency": concurrency,
        },
    )

    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=str(VIDEO_DIR),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=timeout,
        )

        if process.returncode != 0:
            error_output = stderr.decode("utf-8", errors="replace").strip()
            logger.error(
                "Remotion render failed",
                extra={
                    "story_id": story_id,
                    "exit_code": process.returncode,
                    "error": error_output[:500],
                },
            )
            return None

        logger.info(
            "Remotion render complete",
            extra={"story_id": story_id, "output": str(output_path)},
        )
        return output_path

    except asyncio.TimeoutError:
        logger.error(
            "Remotion render timed out",
            extra={"story_id": story_id, "timeout": timeout},
        )
        return None

    except Exception as e:
        logger.error(
            "Remotion render error",
            extra={"story_id": story_id, "error": str(e)},
        )
        return None
