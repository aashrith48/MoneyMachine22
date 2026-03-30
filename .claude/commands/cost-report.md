---
name: cost-report
description: Show API cost breakdown for recent pipeline runs
args: "[date]"
---

# Cost Report Command

Display API usage and estimated costs for pipeline runs.

## Usage
- `/cost-report` — Show today's costs
- `/cost-report 2026-03-22` — Show costs for a specific date

## Steps
1. Read cost logs from `data/costs/` directory
2. Aggregate by service:
   - Claude API (input tokens, output tokens, total cost)
   - ElevenLabs (characters used, cost)
   - fal.ai (images generated, cost)
   - Pexels (API calls, free)
   - Mapbox (map loads, free tier remaining)
3. Show per-video average cost
4. Show daily total vs budget cap
5. Alert if approaching daily budget limit

## Budget Targets
- Target: < $1.00 per video
- Daily cap: configurable in `.env` (default $10)
