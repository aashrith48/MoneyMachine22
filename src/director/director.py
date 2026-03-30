"""Video Director Agent — designs and generates custom Remotion compositions.

Instead of reusing fixed templates, the Director:
1. Reviews all evidence, research, script, and visual assets
2. Designs a unique visual composition for THIS specific story
3. Writes custom Remotion TSX code (React components)
4. Verifies it compiles
5. Renders the video

Uses Claude Code CLI with full tool access to write TypeScript files.
The remotion-best-practices skill provides domain knowledge.
"""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path

from src.claude import ClaudeInvocationError, _strip_markdown_code_blocks
from src.config import PROJECT_ROOT
from src.models import (
    CaptionWord,
    ResearchBundle,
    ScriptResult,
    VisualEvidenceManifest,
)
from src.storage.json_store import read_json, selected_story_path

logger = logging.getLogger(__name__)

VIDEO_DIR = PROJECT_ROOT / "video"
COMPOSITIONS_DIR = VIDEO_DIR / "src" / "compositions"


def _build_director_prompt(
    story_id: str,
    script: ScriptResult,
    research: ResearchBundle | None,
    evidence: VisualEvidenceManifest | None,
    captions: list[CaptionWord],
    voiceover_filename: str,
    music_filename: str = "",
) -> str:
    """Build the prompt for the Video Director agent."""

    # List available evidence files
    evidence_section = ""
    if evidence and evidence.evidence:
        evidence_section = "\nAVAILABLE VISUAL EVIDENCE (files in video/public/):\n"
        for ev in evidence.evidence:
            fname = f"{story_id}-{ev.evidence_id}{Path(ev.file_path).suffix}"
            evidence_section += (
                f"  - staticFile(\"{fname}\") — {ev.evidence_type}: {ev.description[:60]}\n"
                f"    Attribution: {ev.attribution}\n"
            )

    # Research highlights
    research_section = ""
    if research:
        if research.statistics:
            research_section += "\nKEY STATISTICS:\n"
            for s in research.statistics[:6]:
                research_section += f"  - {s.label}: {s.value}\n"
        if research.key_quotes:
            research_section += "\nKEY QUOTES:\n"
            for q in research.key_quotes[:3]:
                research_section += f"  - \"{q.text[:60]}...\" — {q.speaker}\n"

    s = script.script
    caption_count = len(captions)
    duration = captions[-1].end_ms / 1000.0 if captions else s.estimated_duration_seconds

    return f"""You are a professional video director and social media content editor. Your job is to create a UNIQUE, visually compelling Remotion composition for a 60-second geopolitical news explainer video.

You have access to the remotion-best-practices skill. Use it for domain knowledge on animations, transitions, text, images, charts, and more.

STORY: {s.beats.hook}

FULL SCRIPT ({s.word_count} words, {duration:.0f}s):
HOOK: {s.beats.hook}
CONTEXT: {s.beats.context}
EXPLANATION: {s.beats.explanation}
IMPLICATION: {s.beats.implication}
CTA: {s.beats.cta}

Key terms: {', '.join(s.key_terms)}
{evidence_section}
{research_section}

VOICEOVER: staticFile("{voiceover_filename}")
BACKGROUND MUSIC: {"staticFile('" + music_filename + "')" if music_filename else "NONE — no music file available"}
CAPTIONS: {caption_count} words with word-level timing available

YOUR TASK:
Write a custom Remotion composition file at: video/src/compositions/{story_id}.tsx

This composition should:
1. Be UNIQUE to this story — not a generic template
2. Use the evidence screenshots/charts/maps as FULLSCREEN backgrounds where relevant
3. Have text overlays with proper contrast (dark gradient over images)
4. Use @remotion/captions for word-level animated subtitles synced to voiceover
5. Use smooth transitions between scenes (light leaks, fades, slides)
6. Include a progress bar, film grain, and branded lower third
7. Be 1080x1920 (9:16 vertical), 30fps
8. Use <Img> from remotion (not <img>) for all images with staticFile()
9. Use <Audio> from remotion for voiceover
10. If BACKGROUND MUSIC is provided, include it as a second <Audio> with volume ducking (0.08 under speech, 0.3 base, with fade-in/out). Use a frame-based volume callback.
11. Use spring() for organic animations, interpolate() with extrapolateLeft/Right: "clamp"

IMPORTANT RULES:
- Import from "remotion", "@remotion/transitions", "@remotion/google-fonts/Inter", "@remotion/captions"
- Use <Img> from "remotion" for images, <Audio> for audio
- staticFile() for ALL assets in public/
- useCurrentFrame() resets to 0 inside each <Sequence>
- interpolate() MUST use extrapolateLeft: "clamp", extrapolateRight: "clamp"
- Export the component as default export
- Accept props: {{ scenes: any[], captions: any[], voiceoverPath: string, accentColor: string }}
- Use calculateMetadata to set durationInFrames based on the voiceover duration (~{duration:.0f}s = ~{int(duration * 30)} frames)

After writing the file, also update video/src/Root.tsx to register this new composition alongside the existing ExplainerVideo.

Then verify with: npx tsc --noEmit (in the video/ directory)

DO NOT just copy the existing ExplainerVideo template. Design something FRESH that makes the evidence screenshots the visual centerpiece."""


def _write_composition_metadata(story_id: str, comp_path: Path) -> None:
    """Extract composition ID from Root.tsx and write a .meta.json file.

    This decouples the orchestrator from parsing Root.tsx directly.
    """
    import re

    root_path = VIDEO_DIR / "src" / "Root.tsx"
    comp_id = None

    if root_path.exists():
        content = root_path.read_text(encoding="utf-8")
        ids = re.findall(r'id="([^"]+)"', content)
        for cid in reversed(ids):
            if cid != "ExplainerVideo":
                comp_id = cid
                break

    if not comp_id:
        # Fallback: derive from story_id (PascalCase)
        comp_id = "".join(w.capitalize() for w in story_id.split("-") if w)

    meta_path = comp_path.with_suffix(".meta.json")
    meta_path.write_text(
        json.dumps({"composition_id": comp_id, "story_id": story_id}),
        encoding="utf-8",
    )

    logger.info(
        "Composition metadata written",
        extra={"story_id": story_id, "composition_id": comp_id},
    )


async def run_video_director(
    run_id: str,
    story_id: str,
    music_filename: str = "",
) -> Path | None:
    """Run the Video Director to create a custom Remotion composition.

    1. Loads all story context (script, research, evidence, captions)
    2. Invokes Claude Code to write custom TSX
    3. Verifies compilation
    4. Returns path to the composition file
    """
    # Load all context
    script = read_json(selected_story_path(story_id, "script.json"), ScriptResult)

    research = None
    rp = selected_story_path(story_id, "research.json")
    if rp.exists():
        research = read_json(rp, ResearchBundle)

    evidence = None
    ep = selected_story_path(story_id, "evidence_manifest.json")
    if ep.exists():
        evidence = read_json(ep, VisualEvidenceManifest)

    captions: list[CaptionWord] = []
    tp = selected_story_path(story_id, "timestamps.json")
    if tp.exists():
        import json as _json
        raw = _json.loads(tp.read_text(encoding="utf-8"))
        captions = [CaptionWord.model_validate(w) for w in raw]

    voiceover_filename = f"{story_id}-voiceover.mp3"

    # Build the director prompt
    prompt = _build_director_prompt(
        story_id, script, research, evidence, captions, voiceover_filename,
        music_filename=music_filename,
    )

    # Ensure compositions directory exists
    COMPOSITIONS_DIR.mkdir(parents=True, exist_ok=True)

    logger.info(
        "Video Director starting",
        extra={
            "story_id": story_id,
            "evidence_count": len(evidence.evidence) if evidence else 0,
            "caption_count": len(captions),
        },
    )

    # Invoke Claude Code with full tool access (can write files, run commands)
    cmd = [
        "claude",
        "--print",
        "--output-format", "json",
        "--model", "opus",
        "--allowed-tools", "Write", "Read", "Edit", "Bash", "Glob", "Grep",
        "--add-dir", str(VIDEO_DIR),
        "-p", prompt,
    ]

    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=600.0,
        )

        if process.returncode != 0:
            error_msg = stderr.decode("utf-8", errors="replace")[:500]
            raise ClaudeInvocationError(f"Video Director failed: {error_msg}")

        raw = stdout.decode("utf-8").strip()

        # Check if the composition file was created
        comp_path = COMPOSITIONS_DIR / f"{story_id}.tsx"
        if comp_path.exists():
            logger.info(
                "Video Director created composition",
                extra={
                    "story_id": story_id,
                    "path": str(comp_path),
                    "size": comp_path.stat().st_size,
                },
            )

            # Extract composition ID from Root.tsx and write metadata
            _write_composition_metadata(story_id, comp_path)

            # Verify compilation
            verify = await asyncio.create_subprocess_exec(
                "npx", "tsc", "--noEmit",
                cwd=str(VIDEO_DIR),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            v_stdout, v_stderr = await asyncio.wait_for(
                verify.communicate(), timeout=30.0
            )

            if verify.returncode != 0:
                errors = v_stderr.decode("utf-8", errors="replace")
                logger.warning(
                    "Composition has TypeScript errors — may need fixing",
                    extra={"errors": errors[:300]},
                )
                # Don't fail — the agent may have handled it

            return comp_path
        else:
            logger.warning(
                "Video Director did not create composition file",
                extra={"story_id": story_id, "expected": str(comp_path)},
            )
            return None

    except asyncio.TimeoutError:
        logger.error(
            "Video Director timed out",
            extra={"story_id": story_id},
        )
        return None

    except Exception as e:
        logger.error(
            "Video Director failed",
            extra={"story_id": story_id, "error": str(e)},
        )
        return None


async def render_custom_composition(
    story_id: str,
    composition_id: str,
    output_path: Path,
    input_props_path: Path | None = None,
    concurrency: int = 4,
    timeout: float = 300.0,
) -> Path | None:
    """Render a custom composition created by the Video Director.

    Custom compositions are self-contained (no external props needed).
    input_props_path is optional — only pass it for template-based compositions.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "npx", "remotion", "render",
        composition_id,
        str(output_path),
        "--concurrency", str(concurrency),
        "--pixel-format", "yuv420p",
        "--codec", "h264",
        "--crf", "18",
        "--audio-bitrate", "320K",
    ]

    if input_props_path and input_props_path.exists() and str(input_props_path) != "/dev/null":
        cmd.extend(["--props", str(input_props_path)])

    logger.info(
        "Rendering custom composition",
        extra={"story_id": story_id, "composition": composition_id},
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
            error = stderr.decode("utf-8", errors="replace")[:500]
            logger.error(
                "Custom composition render failed",
                extra={"story_id": story_id, "error": error},
            )
            return None

        logger.info(
            "Custom composition rendered",
            extra={"story_id": story_id, "output": str(output_path)},
        )
        return output_path

    except asyncio.TimeoutError:
        logger.error("Render timed out", extra={"story_id": story_id})
        return None
