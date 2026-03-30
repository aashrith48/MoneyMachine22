# Money Machine 22 - Automated Political Content Generation

## Project Overview

Automated pipeline that generates 60-second political/geopolitical explainer videos from current news sources. Ingests news → ranks stories → generates scripts → reviews for accuracy/bias → creates visual assets → assembles video → human approval → distributes.

## Tech Stack

- **Python 3.12+** — Pipeline orchestration, data models, ingestion, asset generation
- **TypeScript/Remotion** — Programmatic video rendering (React-based, 9:16 vertical)
- **Claude Code CLI (subscription)** — AI orchestrator for ranking, scripting, fact-checking, bias detection. NOT the anthropic Python SDK.
- **edge-tts** — Free TTS voiceover (Microsoft Edge voices)
- **faster-whisper** — Word-level timestamp generation for caption sync (GPU or CPU)
- **ComfyUI + Flux.1-schnell** — Self-hosted AI image generation on RTX 3080
- **ACE-Step** — Local AI music generation (requires separate install, GPU)
- **Pexels + Pixabay** — Free stock photo APIs
- **react-simple-maps** — SVG world/country maps inside Remotion
- **recharts** — Animated data charts inside Remotion
- **@remotion/captions** — TikTok-style word-level animated subtitles
- **tenacity** — Retry with exponential backoff for HTTP requests

## Current Status

- **Phase 1** (COMPLETE): News ingestion + ranking + research + evidence gathering + script generation
- **Phase 2** (COMPLETE): TTS + timestamps + background music (ACE-Step) + custom Remotion rendering
- **Phase 3** (COMPLETE): Image assets (ComfyUI/Flux + Pexels/Pixabay stock photos)
- **Phase 4** (COMPLETE): Fact-check + bias detection + rewrite loop + human approval gate
- **Phase 5** (NOT STARTED): Distribution automation (YouTube, TikTok, X)

**262 tests passing, 80%+ coverage. Full E2E pipeline verified with real news data. Quality Review Agent available (optional, post-render).**

## Architecture

```
News Sources (RSS + NewsAPI + GDELT)
  → Ingestion (dedup + filter + rotating UA)
  → Ranking (Sonnet — novelty/complexity/virality scoring)
  → Research (Opus + WebSearch — deep topic research, statistics, timeline)
  → Evidence Gathering (Sonnet + Playwright — screenshots of articles, charts, maps)
  → Script Generation (Opus — beat-structured scripts with research data)
  → Review Pipeline:
      → Fact-Check + Bias Detection (Opus, parallel)
      → Auto-Rewrite (if REVISE recommendation)
      → Human Approval Gate (MANDATORY)
  → TTS (edge-tts → voiceover.mp3)
  → Timestamps (faster-whisper → word-level captions)
  → Background Music (ACE-Step → background.mp3, GPU-sequential)
  → Custom Remotion Render (per-story TSX, CRF 18, 320K audio)
  → Quality Review Agent (optional, post-render frame analysis)
  → output.mp4
```

All pipeline stages communicate via JSON artifacts in `data/`. GPU tasks (ACE-Step music, ComfyUI images) run sequentially.

## Key Conventions

### Python (src/)
- Use **Pydantic v2** for all data models (`frozen=True` for immutability)
- All Claude AI calls go through `src/claude.py` — shared `invoke_claude()` utility
- Claude prompts stored as text files in `config/prompts/` — never hardcode prompts
- Use `httpx.AsyncClient` for all HTTP (async only)
- HTTP requests use `src/ingestion/http_utils.py` for rotating User-Agent + tenacity retry logic
- Use `asyncio.TaskGroup` for concurrent I/O, GPU tasks sequential
- Storage is JSON-file-based via `src/storage/`
- Stage independence: each stage reads/writes JSON files, no in-memory chaining
- Include `{run_id}` in data paths for concurrent run isolation

### TypeScript (video/)
- Remotion 4.0.441 renders 9:16 vertical video (1080x1920) at 30fps
- 8 scene templates + shared components (AnimatedBackground, FilmGrain, ProgressBar, LowerThird)
- `TransitionSeries` for scene composition, `calculateMetadata` for dynamic duration
- `@remotion/captions` for word-level animated subtitles
- All `@remotion/*` packages must be identical versions

### Data Flow
- Raw articles: `data/raw/{YYYY-MM-DD}/{run_id}/articles.json`
- Ranked stories: `data/ranked/{YYYY-MM-DD}/{run_id}/ranked.json`
- Selected stories: `data/selected/{story_id}/`
  - Metadata: `story.json`, `script.json`, `research.json`
  - Review: `fact_check.json`, `bias_detection.json`, `review.json`
  - Evidence: `evidence_manifest.json`, `evidence/` (screenshots, charts)
  - Audio: `voiceover.mp3`, `timestamps.json`, `background_music.mp3`
  - Video: `remotion_input.json`, `assets/`, `output.mp4`
  - Quality: `quality_review.json` (optional, post-render)
- Run tracking: `data/runs/{run_id}/run_status.json`

## Commands

```bash
# Full pipeline
python -m src.orchestrator --phase all --auto-approve

# Specific phases
python -m src.orchestrator --phase ingest
python -m src.orchestrator --phase 1              # ingest → rank → script
python -m src.orchestrator --phase 4 --story-id X # review specific story
python -m src.orchestrator --phase 2 --story-id X # render specific story

# Options: --run-id ID, --max-stories N, --auto-approve

# Dev
make test    # pytest with 80% coverage gate
make lint    # ruff check + format
```

## Critical Rules

1. **Human approval is mandatory** — Never auto-publish without human review
2. **No AI images of real people** — Content policy enforcement
3. **Always cite sources** — Video descriptions must include source URLs
4. **Immutable data models** — All Pydantic models use `frozen=True`
5. **Stage independence** — Each stage reads/writes JSON, no in-memory chaining
6. **GPU tasks sequential** — RTX 3080 can't run whisper + Flux simultaneously
7. **TTS before scene planning** — Scene timing must use real audio duration

## Environment Variables

See `.env.example` for required keys. At minimum:
- `NEWSAPI_KEY` — Required for NewsAPI source
- `PEXELS_API_KEY` — Required for stock photos
- `HUMAN_APPROVAL_REQUIRED=true` — Non-negotiable
