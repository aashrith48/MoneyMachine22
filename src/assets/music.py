"""Background music generation via ACE-Step.

Generates custom 60-65 second instrumental background tracks
for news explainer videos. Uses ACE-Step AI music generation
running locally on GPU.

GPU CONSTRAINT: Cannot run simultaneously with ComfyUI/Flux.
Generate music BEFORE or AFTER image generation, never concurrent.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

ACESTEP_DIR = Path("/home/aashrit48/Documents/GitHub/ACE-Step")
ACESTEP_PYTHON = ACESTEP_DIR / ".venv" / "bin" / "python"
MUSIC_LIBRARY = Path("/home/aashrit48/Documents/money-machine-22/data/assets/music")

# Mood presets for different story types
MOOD_PRESETS = {
    "tense": "tense ambient news background music, electronic, subtle pulsing synthesizer, no vocals, documentary style, dark mood, suspenseful",
    "urgent": "urgent breaking news background music, fast electronic pulses, no vocals, dramatic tension, alarm-like tones",
    "calm": "calm ambient news background, gentle electronic pads, no vocals, thoughtful documentary style, contemplative",
    "dramatic": "dramatic cinematic news score, orchestral tension, no vocals, building intensity, geopolitical documentary",
    "hopeful": "hopeful uplifting news background, warm electronic tones, no vocals, optimistic documentary style, resolution",
    "neutral": "neutral news broadcast background, subtle electronic ambience, no vocals, professional documentary tone",
}


def _detect_mood(script_text: str) -> str:
    """Detect the story mood from script text for music selection."""
    text = script_text.lower()

    if any(w in text for w in ["war", "crisis", "attack", "strike", "bomb", "kill", "dead", "military"]):
        return "tense"
    if any(w in text for w in ["breaking", "urgent", "emergency", "record", "crash", "surge", "spike"]):
        return "urgent"
    if any(w in text for w in ["peace", "deal", "agreement", "resolution", "hope", "recover"]):
        return "hopeful"
    if any(w in text for w in ["dramatic", "historic", "unprecedented", "escalat"]):
        return "dramatic"
    if any(w in text for w in ["analysis", "explain", "context", "background"]):
        return "calm"

    return "neutral"


async def generate_music_track(
    prompt: str,
    output_path: Path,
    duration: float = 65.0,
    seed: int = 42,
) -> Path | None:
    """Generate a music track using ACE-Step.

    Runs ACE-Step in a subprocess with its own venv.
    Returns output path on success, None on failure.
    """
    if not ACESTEP_PYTHON.exists():
        logger.warning("ACE-Step not installed at %s", ACESTEP_DIR)
        return None

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # ACE-Step saves to ./outputs/ with auto-generated names
    # We'll generate there and move the file
    script = f"""
import os, sys
sys.path.insert(0, '{ACESTEP_DIR}')
from acestep.pipeline_ace_step import ACEStepPipeline

pipe = ACEStepPipeline(dtype='bfloat16', cpu_offload=True)
result = pipe(
    prompt='''{prompt}''',
    lyrics='',
    audio_duration={duration},
    infer_step=10,
    guidance_scale=7.0,
    scheduler_type='euler',
    cfg_type='apg',
    omega_scale=10.0,
    manual_seeds=[{seed}],
    guidance_interval=0.5,
    use_erg_tag=True,
    use_erg_lyric=True,
    use_erg_diffusion=True,
)
# Result is a list of file paths
if result and len(result) > 0:
    src = result[0]
    if os.path.exists(src):
        import shutil
        shutil.move(src, '{output_path}')
        print(f'MUSIC_OK:{output_path}')
    else:
        print(f'MUSIC_FAIL:file not found: {{src}}')
else:
    print('MUSIC_FAIL:no result')
"""

    try:
        process = await asyncio.create_subprocess_exec(
            str(ACESTEP_PYTHON), "-c", script,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=str(ACESTEP_DIR),
        )

        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=300.0,
        )

        output = stdout.decode("utf-8")
        if "MUSIC_OK:" in output:
            logger.info("Music generated", extra={"output": str(output_path)})
            return output_path
        else:
            logger.warning(
                "Music generation failed",
                extra={"output": output[:200], "stderr": stderr.decode()[:200]},
            )
            return None

    except asyncio.TimeoutError:
        logger.error("Music generation timed out")
        return None
    except Exception as e:
        logger.error("Music generation error", extra={"error": str(e)})
        return None


async def get_or_generate_music(
    script_text: str,
    story_id: str,
    output_dir: Path | None = None,
) -> Path | None:
    """Get a background music track for a story.

    First checks the music library for a pre-generated track matching the mood.
    If none exists, generates one with ACE-Step.
    """
    mood = _detect_mood(script_text)
    logger.info("Detected mood", extra={"mood": mood, "story_id": story_id})

    # Check library for existing track
    MUSIC_LIBRARY.mkdir(parents=True, exist_ok=True)
    existing = list(MUSIC_LIBRARY.glob(f"{mood}_*.wav"))
    if existing:
        track = existing[0]
        logger.info("Using existing music track", extra={"track": track.name, "mood": mood})
        return track

    # Generate new track
    prompt = MOOD_PRESETS.get(mood, MOOD_PRESETS["neutral"])
    output_path = MUSIC_LIBRARY / f"{mood}_{story_id[:20]}.wav"

    logger.info("Generating new music track", extra={"mood": mood, "story_id": story_id})
    result = await generate_music_track(prompt, output_path, duration=65.0)

    return result
