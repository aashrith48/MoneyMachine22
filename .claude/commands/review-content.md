---
name: review-content
description: Review generated scripts and videos for quality, accuracy, and bias
args: "[story_id]"
---

# Review Content Command

Review a generated story's script and video before approval.

## Usage
- `/review-content {story_id}` — Review a specific story
- `/review-content latest` — Review the most recently generated story

## Steps
1. Read `data/selected/{story_id}/script.json` — display the full script with beat labels
2. Read `data/selected/{story_id}/review.json` — show fact-check and bias results
3. If video exists, note the path to `output.mp4`
4. Highlight any flagged claims or biased phrases
5. Provide recommendation: APPROVE, REVISE, or REJECT
6. If APPROVE: update review.json with approval status
7. If REVISE: identify specific sections to rewrite and re-run script writer

## Review Criteria
- All claims verified against sources?
- Bias score < 5?
- Word count in 130-160 range?
- Beat structure complete?
- No content policy violations?
