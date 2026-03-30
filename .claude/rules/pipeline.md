# Pipeline Rules

## Data Immutability
- All Pydantic models MUST use `frozen=True`
- Pipeline stages communicate ONLY via JSON files in `data/`
- Never modify upstream artifacts — each stage writes its own output

## Claude Code CLI Usage
- All prompts live in `config/prompts/*.txt` — never hardcode
- All AI calls go through `src/claude.py` — shared `invoke_claude()` and `invoke_claude_list()` utilities
- Claude Code CLI invoked via subprocess: `claude --print --output-format json -p <prompt>`
- Validate all Claude responses with Pydantic before proceeding
- Retry once on timeout, then fall back
- Log prompt file hash for reproducibility

## Error Handling
- Each pipeline stage must be independently re-runnable
- On failure, log the error and continue with next story (don't crash the whole run)
- Asset generation failures fall back to KineticText scene type
- Never silently swallow errors — always log with context

## Content Safety
- No AI-generated images of real named individuals
- All scripts must pass fact-check and bias detection before approval
- Source URLs must be preserved through the entire pipeline
- Human approval gate is non-negotiable for publishing
