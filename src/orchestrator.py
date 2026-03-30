"""Main pipeline orchestrator.

Entry point for all pipeline phases. Handles CLI args, phase routing,
run tracking, and per-story error handling.

Full pipeline flow:
  Phase 1: Ingest → Rank → Select → Script
  Phase 4: Fact-check → Bias detect → Human approval
  Phase 2: TTS → Timestamps → Scene plan → Assets → Serialize → Render

Usage: python -m src.orchestrator --phase {ingest,1,2,4,all} [--story-id ID] [--run-id ID]
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import uuid
from datetime import date
from pathlib import Path

from src.config import Phase, Settings, get_settings, validate_phase_requirements
from src.storage.json_store import ensure_data_dirs, read_json, selected_story_dir, selected_story_path
from src.storage.run_tracker import RunTracker

logger = logging.getLogger(__name__)


def _setup_logging() -> None:
    """Configure structured logging for the pipeline."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-8s %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Money Machine 22 — Automated Content Pipeline",
    )
    parser.add_argument(
        "--phase",
        type=str,
        required=True,
        choices=["ingest", "1", "2", "4", "all"],
        help="Pipeline phase to run",
    )
    parser.add_argument(
        "--story-id",
        type=str,
        default=None,
        help="Specific story ID (for render/review on single story)",
    )
    parser.add_argument(
        "--run-id",
        type=str,
        default=None,
        help="Run ID (auto-generated if not provided)",
    )
    parser.add_argument(
        "--max-stories",
        type=int,
        default=None,
        help="Override max stories per run",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Auto-approve stories that pass fact-check + low bias (still logs decisions)",
    )
    return parser.parse_args(argv)


def _discover_story_dirs(run_id: str) -> list[Path]:
    """Discover story directories from data/selected/ for pipeline resume."""
    from src.storage.json_store import DATA_DIR

    selected_dir = DATA_DIR / "selected"
    if not selected_dir.exists():
        return []

    dirs = [d for d in selected_dir.iterdir() if d.is_dir() and (d / "story.json").exists()]
    return sorted(dirs)


# ---------------------------------------------------------------------------
# Phase 1: Ingest → Rank → Select → Script
# ---------------------------------------------------------------------------

async def run_phase1(
    tracker: RunTracker,
    settings: Settings,
    max_stories: int | None = None,
) -> list[Path]:
    """Phase 1: Ingestion → Ranking → Selection → Script Generation.

    Returns list of story directory paths that have scripts.
    """
    from src.ingestion import run_ingestion
    from src.ranking import run_ranking, select_top_stories
    from src.scripting import run_scripting

    run_id = tracker.run_id
    today = tracker.status.date
    story_limit = max_stories or settings.max_stories_per_run

    # Stage: Ingestion
    if not tracker.should_skip_stage("ingestion"):
        tracker.start_stage("ingestion")
        try:
            ingestion_path = await run_ingestion(run_id, today, settings)
            tracker.complete_stage("ingestion")
        except Exception as e:
            tracker.fail_stage("ingestion", str(e))
            logger.error("Ingestion failed", extra={"run_id": run_id, "error": str(e)})
            return []
    else:
        logger.info("Skipping ingestion (already completed)")
        from src.storage.json_store import raw_articles_path
        ingestion_path = raw_articles_path(today, run_id)

    # Stage: Ranking
    if not tracker.should_skip_stage("ranking"):
        tracker.start_stage("ranking")
        try:
            ranking_path = await run_ranking(run_id, today, ingestion_path)
            tracker.complete_stage("ranking")
        except Exception as e:
            tracker.fail_stage("ranking", str(e))
            logger.error("Ranking failed", extra={"run_id": run_id, "error": str(e)})
            return []
    else:
        logger.info("Skipping ranking (already completed)")
        from src.storage.json_store import ranked_path
        ranking_path = ranked_path(today, run_id)

    # Stage: Selection
    if not tracker.should_skip_stage("selection"):
        tracker.start_stage("selection")
        try:
            story_dirs = await select_top_stories(
                run_id, today, ranking_path, story_limit
            )
            tracker.complete_stage("selection")
        except Exception as e:
            tracker.fail_stage("selection", str(e))
            logger.error("Selection failed", extra={"run_id": run_id, "error": str(e)})
            return []
    else:
        logger.info("Skipping selection (already completed)")
        story_dirs = _discover_story_dirs(run_id)

    # Stage: Research (per-story, extracts structured data for scripting + scene planning)
    research_bundles: dict[str, object] = {}
    if not tracker.should_skip_stage("research"):
        tracker.start_stage("research")
        from src.research import run_research

        for story_dir in story_dirs:
            story_id = story_dir.name
            try:
                bundle = await run_research(run_id, story_id, today)
                research_bundles[story_id] = bundle
            except Exception as e:
                logger.warning(
                    "Research failed — proceeding without research data",
                    extra={"story_id": story_id, "error": str(e)},
                )
        tracker.complete_stage("research")
    else:
        logger.info("Skipping research (already completed)")
        # Load existing research bundles from disk
        from src.models import ResearchBundle
        for story_dir in story_dirs:
            rp = selected_story_path(story_dir.name, "research.json")
            if rp.exists():
                research_bundles[story_dir.name] = read_json(rp, ResearchBundle)

    # Stage: Visual Evidence Gathering (per-story, captures screenshots/photos)
    if not tracker.should_skip_stage("evidence"):
        tracker.start_stage("evidence")
        from src.evidence import gather_evidence

        for story_dir in story_dirs:
            story_id = story_dir.name
            try:
                research = research_bundles.get(story_id)
                await gather_evidence(run_id, story_id, research=research)
            except Exception as e:
                logger.warning(
                    "Evidence gathering failed — proceeding without evidence",
                    extra={"story_id": story_id, "error": str(e)},
                )
        tracker.complete_stage("evidence")
    else:
        logger.info("Skipping evidence gathering (already completed)")

    # Stage: Scripting (per-story, with research data)
    if not tracker.should_skip_stage("scripting"):
        tracker.start_stage("scripting")
        scripted_dirs: list[Path] = []

        for story_dir in story_dirs:
            story_id = story_dir.name
            try:
                research = research_bundles.get(story_id)
                await run_scripting(run_id, story_id, research=research)
                scripted_dirs.append(story_dir)
            except Exception as e:
                logger.error(
                    "Script generation failed for story",
                    extra={"run_id": run_id, "story_id": story_id, "error": str(e)},
                )

        if scripted_dirs:
            tracker.complete_stage("scripting")
        else:
            tracker.fail_stage("scripting", "All stories failed scripting")

        logger.info(
            "Scripting complete",
            extra={"succeeded": len(scripted_dirs), "failed": len(story_dirs) - len(scripted_dirs)},
        )
        return scripted_dirs
    else:
        logger.info("Skipping scripting (already completed)")
        return story_dirs


# ---------------------------------------------------------------------------
# Phase 4: Review — Fact-check → Bias detect → Human approval
# ---------------------------------------------------------------------------

async def run_phase4(
    tracker: RunTracker,
    story_dirs: list[Path],
    auto_approve: bool = False,
) -> list[Path]:
    """Phase 4: Review pipeline for each story.

    Returns list of APPROVED story directories only.
    """
    from src.review import run_fact_check, run_bias_detection, request_approval
    from src.review.approval import present_for_review
    from src.scripting import run_scripting

    if not tracker.should_skip_stage("review"):
        tracker.start_stage("review")
        approved_dirs: list[Path] = []

        for story_dir in story_dirs:
            story_id = story_dir.name

            try:
                # Fact-check + Bias detection in PARALLEL (independent stages)
                logger.info("Running fact-check + bias detection in parallel", extra={"story_id": story_id})
                fc_result, bias_result = await asyncio.gather(
                    run_fact_check(story_id),
                    run_bias_detection(story_id),
                )

                # Check if auto-rewrite is needed
                summary = present_for_review(story_id, fc_result, bias_result)
                recommendation = summary["recommendation"]

                if recommendation.startswith("REVISE"):
                    logger.info(
                        "Auto-rewriting script based on review feedback",
                        extra={"story_id": story_id, "recommendation": recommendation},
                    )

                    # Build rewrite instructions from review results
                    rewrite_parts: list[str] = []
                    for claim in fc_result.claims:
                        status = claim.status if isinstance(claim.status, str) else claim.status.value
                        if status in ("contradicted", "exaggerated", "unverified"):
                            correction = claim.suggested_correction or "needs verification"
                            rewrite_parts.append(f"- Claim '{claim.claim[:60]}' is {status}: {correction}")
                    for item in bias_result.flagged_items:
                        sev = item.severity if isinstance(item.severity, str) else item.severity.value
                        if sev in ("high", "medium"):
                            rewrite_parts.append(f"- Bias ({item.issue_type}): {item.description[:80]}. Suggestion: {item.suggestion[:80]}")
                    if bias_result.missing_perspectives:
                        rewrite_parts.append(f"- Missing perspectives: {', '.join(bias_result.missing_perspectives[:3])}")

                    rewrite_feedback = "\n".join(rewrite_parts)

                    # Rewrite script (max 1 attempt)
                    try:
                        await run_scripting(
                            tracker.run_id, story_id,
                            rewrite_feedback=rewrite_feedback,
                        )

                        # Re-run review on rewritten script
                        logger.info("Re-reviewing rewritten script", extra={"story_id": story_id})
                        fc_result = await run_fact_check(story_id)
                        bias_result = await run_bias_detection(story_id)
                    except Exception as rewrite_err:
                        logger.warning(
                            "Rewrite failed — using original script",
                            extra={"story_id": story_id, "error": str(rewrite_err)},
                        )

                # Human approval (with possibly updated review results)
                decision = await request_approval(
                    story_id, fc_result, bias_result,
                    auto_approve_pass=auto_approve,
                )

                if decision.approved:
                    approved_dirs.append(story_dir)
                    logger.info("Story APPROVED", extra={"story_id": story_id})
                else:
                    logger.info(
                        "Story REJECTED",
                        extra={"story_id": story_id, "notes": decision.reviewer_notes},
                    )

            except Exception as e:
                logger.error(
                    "Review failed for story",
                    extra={"story_id": story_id, "error": str(e)},
                )

        tracker.complete_stage("review")

        logger.info(
            "Review complete",
            extra={
                "total": len(story_dirs),
                "approved": len(approved_dirs),
                "rejected": len(story_dirs) - len(approved_dirs),
            },
        )
        return approved_dirs
    else:
        logger.info("Skipping review (already completed)")
        return story_dirs


# ---------------------------------------------------------------------------
# Phase 2: TTS → Timestamps → Scene Plan → Assets → Serialize → Render
# ---------------------------------------------------------------------------

async def run_phase2(
    tracker: RunTracker,
    story_dirs: list[Path],
    settings: Settings,
) -> list[Path]:
    """Phase 2: TTS + Timestamps + Video Director + Render.

    The Video Director designs and writes a custom Remotion composition
    for each story — no templates, fully unique visuals.

    Returns list of story dirs that successfully rendered.
    """
    from src.assets.tts import generate_voiceover
    from src.assets.timestamps import generate_timestamps
    from src.director import run_video_director, render_custom_composition
    from src.models import ScriptResult, CaptionWord, VisualEvidenceManifest
    from src.storage.json_store import read_json, selected_story_path

    run_id = tracker.run_id
    rendered_dirs: list[Path] = []

    if not tracker.should_skip_stage("render"):
        tracker.start_stage("render")

        for story_dir in story_dirs:
            story_id = story_dir.name

            try:
                logger.info("=== Processing story for video ===", extra={"story_id": story_id})

                # 1. Read script
                script_result = read_json(
                    selected_story_path(story_id, "script.json"), ScriptResult
                )
                script = script_result.script

                # 2. TTS voiceover
                logger.info("Generating voiceover", extra={"story_id": story_id})
                voiceover_path = selected_story_path(story_id, "voiceover.mp3")
                tts_result = await generate_voiceover(
                    script.full_text, voiceover_path
                )

                if tts_result is None:
                    logger.warning(
                        "TTS failed — rendering text-only video",
                        extra={"story_id": story_id},
                    )

                # 3. Word-level timestamps (GPU, sequential)
                timestamps_path = selected_story_path(story_id, "timestamps.json")

                if tts_result:
                    logger.info("Generating timestamps", extra={"story_id": story_id})
                    await generate_timestamps(voiceover_path, timestamps_path)
                else:
                    timestamps_path.parent.mkdir(parents=True, exist_ok=True)
                    timestamps_path.write_text("[]", encoding="utf-8")

                # 4. Copy voiceover + evidence to Remotion public/
                import shutil
                from src.config import PROJECT_ROOT

                remotion_public = PROJECT_ROOT / "video" / "public"
                remotion_public.mkdir(parents=True, exist_ok=True)

                if tts_result and voiceover_path.exists():
                    vo_filename = f"{story_id}-voiceover.mp3"
                    shutil.copy2(voiceover_path, remotion_public / vo_filename)

                # Copy evidence files to video/public/ for staticFile()
                evidence_path = selected_story_path(story_id, "evidence_manifest.json")
                if evidence_path.exists():
                    evidence = read_json(evidence_path, VisualEvidenceManifest)
                    for ev in evidence.evidence:
                        if ev.file_path:
                            ef = Path(ev.file_path)
                            if ef.exists():
                                dest = f"{story_id}-{ev.evidence_id}{ef.suffix}"
                                shutil.copy2(ef, remotion_public / dest)

                # 5. Background music generation (GPU — sequential with timestamps)
                music_filename = ""
                try:
                    from src.assets.music import get_or_generate_music
                    logger.info("Generating background music", extra={"story_id": story_id})
                    music_path = await get_or_generate_music(script.full_text, story_id)
                    if music_path and music_path.exists():
                        music_filename = f"{story_id}-bgm.wav"
                        shutil.copy2(music_path, remotion_public / music_filename)
                        logger.info("Music ready", extra={"mood": music_filename})
                except Exception as e:
                    logger.warning("Music generation failed — continuing without music",
                                   extra={"error": str(e)})

                # 6. VIDEO DIRECTOR — designs and writes custom Remotion composition
                logger.info("Video Director designing custom composition", extra={"story_id": story_id})
                comp_path = await run_video_director(run_id, story_id, music_filename=music_filename)

                if comp_path is None:
                    logger.error(
                        "Video Director failed — no composition created",
                        extra={"story_id": story_id},
                    )
                    continue

                # 6. Render the custom composition
                # Read composition ID from metadata written by the Director
                comp_meta_path = comp_path.with_suffix(".meta.json")
                custom_comp_id = None

                if comp_meta_path.exists():
                    import json as _json
                    meta = _json.loads(comp_meta_path.read_text(encoding="utf-8"))
                    custom_comp_id = meta.get("composition_id")

                if not custom_comp_id:
                    # Fallback: scan Root.tsx for the composition ID (legacy)
                    import re
                    root_path = PROJECT_ROOT / "video" / "src" / "Root.tsx"
                    if root_path.exists():
                        root_content = root_path.read_text()
                        comp_ids = re.findall(r'id="([^"]+)"', root_content)
                        for cid in reversed(comp_ids):
                            if cid != "ExplainerVideo":
                                custom_comp_id = cid
                                break

                if not custom_comp_id:
                    logger.error("No custom composition ID found", extra={"story_id": story_id})
                    continue

                logger.info(
                    "Rendering custom composition",
                    extra={"story_id": story_id, "composition_id": custom_comp_id},
                )

                output_mp4 = selected_story_path(story_id, "output.mp4")
                render_result = await render_custom_composition(
                    story_id, custom_comp_id, output_mp4
                )

                if render_result:
                    rendered_dirs.append(story_dir)
                    logger.info(
                        "Video rendered successfully",
                        extra={"story_id": story_id, "output": str(output_mp4)},
                    )
                else:
                    logger.error(
                        "Remotion render failed",
                        extra={"story_id": story_id},
                    )

            except Exception as e:
                logger.error(
                    "Video pipeline failed for story",
                    extra={"story_id": story_id, "error": str(e)},
                )

        if rendered_dirs:
            tracker.complete_stage("render")
        else:
            tracker.fail_stage("render", "No stories rendered successfully")

        logger.info(
            "Rendering complete",
            extra={"succeeded": len(rendered_dirs), "failed": len(story_dirs) - len(rendered_dirs)},
        )
    else:
        logger.info("Skipping render (already completed)")

    return rendered_dirs


# ---------------------------------------------------------------------------
# Pipeline entrypoints
# ---------------------------------------------------------------------------

async def run_pipeline(
    phase: Phase,
    run_id: str,
    settings: Settings,
    max_stories: int | None = None,
    auto_approve: bool = False,
    story_id: str | None = None,
) -> None:
    """Run the specified pipeline phase."""
    today = date.today().isoformat()

    tracker = RunTracker(run_id, today)
    tracker.start_run()

    try:
        if phase == Phase.INGEST:
            if not tracker.should_skip_stage("ingestion"):
                tracker.start_stage("ingestion")
                from src.ingestion import run_ingestion
                await run_ingestion(run_id, today, settings)
                tracker.complete_stage("ingestion")

        elif phase == Phase.PHASE1:
            await run_phase1(tracker, settings, max_stories)

        elif phase == Phase.PHASE4:
            # Review only — run on existing story dirs
            if story_id:
                story_dirs = [selected_story_dir(story_id)]
            else:
                story_dirs = _discover_story_dirs(run_id)
            await run_phase4(tracker, story_dirs, auto_approve)

        elif phase == Phase.PHASE2:
            # Render only — run on existing story dirs
            if story_id:
                story_dirs = [selected_story_dir(story_id)]
            else:
                story_dirs = _discover_story_dirs(run_id)
            await run_phase2(tracker, story_dirs, settings)

        elif phase == Phase.ALL:
            # Full pipeline: Phase 1 → Phase 4 → Phase 2
            story_dirs = await run_phase1(tracker, settings, max_stories)

            if not story_dirs:
                logger.warning("No stories produced by Phase 1")
                tracker.complete_run()
                return

            # Phase 4: Review
            approved_dirs = await run_phase4(tracker, story_dirs, auto_approve)

            if not approved_dirs:
                logger.warning("No stories approved — skipping rendering")
                tracker.complete_run()
                return

            # Phase 2+3: TTS + Render
            rendered = await run_phase2(tracker, approved_dirs, settings)

            logger.info(
                "=== FULL PIPELINE COMPLETE ===",
                extra={
                    "run_id": run_id,
                    "stories_ingested": len(story_dirs),
                    "stories_approved": len(approved_dirs),
                    "videos_rendered": len(rendered),
                },
            )

        tracker.complete_run()

    except Exception as e:
        logger.error(
            "Pipeline failed",
            extra={"run_id": run_id, "phase": phase.value, "error": str(e)},
        )
        raise


def main(argv: list[str] | None = None) -> None:
    """Main entry point."""
    _setup_logging()
    args = parse_args(argv)

    phase = Phase(args.phase)
    run_id = args.run_id or f"run-{uuid.uuid4().hex[:8]}"

    logger.info(
        "Pipeline starting",
        extra={"phase": phase.value, "run_id": run_id},
    )

    settings = get_settings()

    # Validate phase requirements
    errors = validate_phase_requirements(settings, phase)
    if errors:
        for error in errors:
            logger.error("Configuration error: %s", error)
        sys.exit(1)

    # Ensure data directories exist
    ensure_data_dirs()

    # Run pipeline
    asyncio.run(run_pipeline(
        phase, run_id, settings,
        max_stories=args.max_stories,
        auto_approve=args.auto_approve,
        story_id=args.story_id,
    ))

    logger.info("Pipeline complete", extra={"run_id": run_id})
