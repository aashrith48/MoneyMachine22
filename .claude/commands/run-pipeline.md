---
name: run-pipeline
description: Execute the content generation pipeline (all phases or specific phase)
args: "[phase_number] [--dry-run]"
---

# Run Pipeline Command

Execute the money-machine-22 content generation pipeline.

## Usage
- `/run-pipeline` — Run full pipeline (all implemented phases)
- `/run-pipeline 1` — Run Phase 1 only (ingest → rank → script)
- `/run-pipeline 2` — Run Phase 2 only (TTS + basic video render)
- `/run-pipeline --dry-run` — Simulate pipeline without API calls

## Steps
1. Check `.env` file exists and has required keys for the requested phase
2. Run `python -m src.orchestrator --phase {phase}` (or `--all` for full)
3. Report: articles ingested, stories ranked, scripts generated
4. If Phase 2+: report render status and output file path
5. Show estimated API cost for the run

## Phase Requirements
- **Phase 1**: ANTHROPIC_API_KEY, NEWSAPI_KEY
- **Phase 2**: + ELEVENLABS_API_KEY, Node.js 18+
- **Phase 3**: + FAL_KEY, PEXELS_API_KEY, MAPBOX_TOKEN
- **Phase 4**: (no additional keys)
- **Phase 5**: + YouTube/TikTok/X API credentials
