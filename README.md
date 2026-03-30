<div align="center">

<h1>Money Machine 22</h1>
<p><strong>Automated 60-second political explainer videos from live news</strong></p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-BSL--1.1-blue.svg?style=for-the-badge" alt="License"></a>
  <img src="https://img.shields.io/badge/python-3.12+-3776AB.svg?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/TypeScript-Remotion-3178C6.svg?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript">
  <img src="https://img.shields.io/badge/AI-Claude_Code-CC785C.svg?style=for-the-badge" alt="Claude Code">
</p>

<p>
  <img src="https://img.shields.io/badge/tests-263_passing-brightgreen?style=flat-square" alt="Tests">
  <img src="https://img.shields.io/badge/coverage-80%25+-brightgreen?style=flat-square" alt="Coverage">
  <img src="https://img.shields.io/badge/phases-4%2F5_complete-blue?style=flat-square" alt="Phases">
</p>

<br/>

Feed it news sources. It ranks stories, writes scripts, gathers evidence,<br/>
generates voiceover, composes music, and renders a custom video — all autonomously.

<br/>

</div>

---

## How It Works

```
News Sources (RSS + NewsAPI + GDELT)
  |
  v
Ingestion ──> Ranking ──> Research ──> Evidence ──> Scripting
  (dedup,       (Claude       (Opus +        (Playwright     (Opus, beat-
   filter,       Sonnet)       WebSearch)      screenshots)    structured)
   retry)
                                                                   |
                                                                   v
                              Video <── Music <── Timestamps <── TTS <── Review
                            Director   (ACE-Step)  (faster-      (edge-   (fact-check +
                            (Opus,      optional)   whisper)      tts)    bias + rewrite
                             custom                                       + approval)
                             TSX)
                               |
                               v
                         Remotion Render ──> output.mp4
                         (1080x1920, 30fps, CRF 18)
```

Each story gets a **unique, custom-designed** Remotion composition — not a template. The Video Director agent reviews all evidence, research, and script context, then writes bespoke React code for that specific story.

## Features

- **Full automation** — From RSS feeds to rendered MP4, zero manual steps (except mandatory human approval)
- **AI-powered pipeline** — Claude Code CLI orchestrates ranking, scripting, fact-checking, bias detection, and visual direction
- **Real evidence** — Playwright captures screenshots of source articles, charts, maps, and social posts as visual proof
- **Deep research** — WebSearch-powered research extracts statistics, timelines, quotes, and geographic references
- **Custom video per story** — Video Director writes unique Remotion TSX per story (not templates)
- **Quality controls** — Fact-check + bias detection + auto-rewrite loop + mandatory human approval gate
- **Word-level captions** — TikTok-style animated subtitles synced to voiceover via faster-whisper
- **Background music** — AI-generated via ACE-Step with mood detection and audio ducking
- **9 scene types** — Title cards, animated maps, data charts, timelines, comparisons, quotes, kinetic text, photo montages, animated counters
- **Cinematic polish** — Film grain, light leak transitions, camera drift, spring physics, glassmorphism panels

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Pipeline orchestration | Python 3.12+, asyncio, Pydantic v2 |
| Video rendering | TypeScript, Remotion 4.0.441 (React) |
| AI orchestration | Claude Code CLI (Opus, Sonnet) |
| Text-to-speech | edge-tts (Microsoft Edge voices) |
| Caption timing | faster-whisper (word-level timestamps) |
| Image generation | ComfyUI + Flux.1-schnell (RTX 3080) |
| Music generation | ACE-Step (local AI, GPU) |
| Stock photos | Pexels + Pixabay APIs |
| Evidence capture | Playwright (headless Chromium) |
| Maps | react-simple-maps (SVG) |
| Charts | recharts (animated) |
| HTTP resilience | tenacity (retry), rotating User-Agent |

## Quick Start

### Prerequisites

- Python 3.12+
- Node.js 18+
- [Claude Code CLI](https://claude.ai/claude-code) (subscription)
- GPU recommended (RTX 3080+ for ComfyUI + faster-whisper)

### Setup

```bash
# Clone
git clone https://github.com/YOUR_USERNAME/money-machine-22.git
cd money-machine-22

# Python
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev,phase2]"

# Remotion
cd video && npm install && cd ..

# Evidence screenshots
playwright install chromium

# Environment
cp .env.example .env
# Edit .env — add NEWSAPI_KEY and PEXELS_API_KEY
```

### Run

```bash
# Full pipeline (1 story, auto-approve for testing)
python -m src.orchestrator --phase all --max-stories 1 --auto-approve

# Individual phases
python -m src.orchestrator --phase ingest              # Fetch news
python -m src.orchestrator --phase 1                   # Ingest → rank → research → evidence → script
python -m src.orchestrator --phase 4 --story-id X      # Review a specific story
python -m src.orchestrator --phase 2 --story-id X      # Render a specific story

# Options: --run-id ID, --max-stories N, --auto-approve, --story-id ID
```

### Optional: ACE-Step Music

```bash
git clone https://github.com/ace-step/ACE-Step ~/Documents/GitHub/ACE-Step
cd ~/Documents/GitHub/ACE-Step && pip install -r requirements.txt
```

### Optional: ComfyUI Image Generation

```bash
# Start ComfyUI with Flux.1-schnell model
cd ~/ComfyUI && python main.py --listen
```

## Pipeline Phases

| Phase | Stages | What Happens |
|-------|--------|-------------|
| **Phase 1** | Ingest → Rank → Research → Evidence → Script | Fetches news from 3 sources, ranks by novelty/virality, deep-researches top stories, captures visual evidence, generates beat-structured scripts |
| **Phase 4** | Fact-check → Bias detection → Rewrite → Approval | Parallel fact-check + bias analysis, auto-rewrites if needed, mandatory human approval gate |
| **Phase 2** | TTS → Timestamps → Music → Video Director → Render | Generates voiceover, word-level captions, background music, custom Remotion composition, renders final MP4 |
| **Phase 5** | Distribution (YouTube, TikTok, X) | *Not yet implemented* |

## Project Structure

```
src/
  ingestion/        RSS, NewsAPI, GDELT fetchers + dedup + content extraction
  ranking/          Claude-powered story scoring and selection
  research/         Deep topic research with WebSearch
  evidence/         Playwright screenshot capture
  scripting/        Beat-structured script generation
  review/           Fact-check, bias detection, approval gate, quality review
  assets/           TTS, timestamps, stock photos, ComfyUI, music generation
  director/         Video Director — writes custom Remotion compositions
  storage/          JSON file store + run tracker
  config.py         Settings from .env + sources.yaml
  claude.py         Centralized Claude Code CLI invocation
  orchestrator.py   Pipeline phase routing + CLI

video/
  src/scenes/       9 scene type components
  src/components/   Shared: AnimatedBackground, FilmGrain, CameraDrift,
                    ProgressBar, LowerThird, GlassPanel
  src/transitions/  Custom transitions (ZoomThrough, light leaks, slides)
  src/compositions/ Custom per-story compositions (generated by Video Director)

config/
  prompts/          Claude prompt templates (never hardcoded)
  sources.yaml      News source configuration (RSS feeds, API queries)

data/               Pipeline artifacts (gitignored, regenerated by pipeline)
```

## Scene Types

| Type | Description |
|------|------------|
| `TITLE_CARD` | Bold headline with spring animation + accent line |
| `MAP_HIGHLIGHT` | Country/region zoom with pulse animation (react-simple-maps) |
| `DATA_CHART` | Animated bar charts with spring physics + counting values |
| `TIMELINE` | Horizontal scrolling event timeline |
| `COMPARISON` | Side-by-side stats with slide-in animation |
| `QUOTE_CARD` | Styled attribution quote with accent bar |
| `KINETIC_TEXT` | Word-by-word text with scale-pop and color emphasis |
| `PHOTO_MONTAGE` | Ken Burns + parallax on photos with pop-up entrance |
| `ANIMATED_COUNTER` | Big number counting up with context label (e.g., "$4.2T") |

## Video Output

- **Format**: 9:16 vertical (1080x1920) for TikTok / YouTube Shorts / Reels
- **Duration**: ~60 seconds
- **Codec**: H.264 (CRF 18) + AAC (320K bitrate)
- **Features**: Word-level animated captions, evidence screenshots as backgrounds, audio ducking on background music, film grain, camera drift, light leak transitions

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `NEWSAPI_KEY` | Yes* | NewsAPI.org API key |
| `PEXELS_API_KEY` | Yes | Pexels stock photo API key |
| `PIXABAY_API_KEY` | No | Pixabay fallback API key |
| `COMFYUI_URL` | No | ComfyUI server (default: `http://localhost:8188`) |
| `GDELT_ENABLED` | No | Enable GDELT source (default: `true`) |
| `MAX_STORIES_PER_RUN` | No | Stories per run (default: `5`) |
| `HUMAN_APPROVAL_REQUIRED` | No | Must be `true` in production (default: `true`) |

<sub>* Required when NewsAPI is enabled in sources.yaml</sub>

## Development

```bash
# Run tests (263 tests, 80%+ coverage gate)
python -m pytest tests/ --cov=src --cov-report=term-missing

# Lint
ruff check src/ tests/
ruff format src/ tests/

# TypeScript check
cd video && npx tsc --noEmit
```

## Critical Rules

1. **Human approval is mandatory** — Never auto-publish without review
2. **No AI images of real people** — Content policy enforcement
3. **Always cite sources** — Video descriptions must include source URLs
4. **Immutable data models** — All Pydantic models use `frozen=True`
5. **Stage independence** — Each stage reads/writes JSON, no in-memory chaining
6. **GPU tasks sequential** — Can't run whisper + Flux + ACE-Step simultaneously

## License

This project is licensed under the [Business Source License 1.1](LICENSE).

**You may**: view, study, modify, and use for personal/educational/research purposes.

**You may not**: use commercially without a paid license from the author.

On **2030-03-30**, the license converts to Apache 2.0.

For commercial licensing inquiries, please open an issue or contact the author.

---

<div align="center">
<sub>Built with Claude Code + Remotion</sub>
</div>
