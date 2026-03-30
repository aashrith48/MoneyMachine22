"""Human approval gate.

Non-negotiable: HUMAN_APPROVAL_REQUIRED=true cannot be bypassed.
Pipeline HALTS for human review after fact-check + bias detection.
Any code that skips this gate is a critical bug.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field

from src.models import BiasResult, FactCheckResult, ReviewStatus
from src.storage.json_store import read_json, selected_story_path, write_json

logger = logging.getLogger(__name__)


class ReviewDecision(BaseModel, frozen=True):
    """Human review decision for a story."""

    story_id: str
    approved: bool
    reviewer_notes: str = ""
    decision_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    fact_check_status: str = ""
    bias_score: int = 0


def present_for_review(
    story_id: str,
    fact_check: FactCheckResult,
    bias: BiasResult,
) -> dict:
    """Format review data for human presentation.

    Returns a summary dict that can be printed or displayed in a UI.
    """
    summary = {
        "story_id": story_id,
        "fact_check": {
            "overall_status": fact_check.overall_status
            if isinstance(fact_check.overall_status, str)
            else fact_check.overall_status.value,
            "claims_checked": len(fact_check.claims),
            "verified": sum(
                1 for c in fact_check.claims if c.status.value == "verified"
            ),
            "unverified": sum(
                1 for c in fact_check.claims if c.status.value == "unverified"
            ),
            "contradicted": sum(
                1 for c in fact_check.claims if c.status.value == "contradicted"
            ),
            "summary": fact_check.summary,
        },
        "bias": {
            "score": bias.bias_score,
            "issues": len(bias.flagged_items),
            "missing_perspectives": bias.missing_perspectives,
            "summary": bias.summary,
        },
        "recommendation": _get_recommendation(fact_check, bias),
    }

    return summary


def _get_recommendation(
    fact_check: FactCheckResult,
    bias: BiasResult,
) -> str:
    """Generate automated recommendation based on review results."""
    status = (
        fact_check.overall_status
        if isinstance(fact_check.overall_status, str)
        else fact_check.overall_status.value
    )

    if status == "fail":
        return "REJECT — fact-check failed (contradicted claims found)"

    if bias.bias_score >= 7:
        return "REJECT — bias score too high, significant rewrite needed"

    if status == "warn" and bias.bias_score >= 4:
        return "REVISE — unverified claims + moderate bias, needs editing"

    if status == "warn":
        return "REVIEW CAREFULLY — some unverified claims, but bias is acceptable"

    if bias.bias_score >= 4:
        return "REVIEW CAREFULLY — fact-check passed, but moderate bias detected"

    return "APPROVE — fact-check passed, bias acceptable"


async def request_approval(
    story_id: str,
    fact_check: FactCheckResult,
    bias: BiasResult,
    auto_approve_pass: bool = False,
) -> ReviewDecision:
    """Request human approval for a story.

    In interactive mode, prints review summary and waits for input.
    In auto mode (auto_approve_pass=True), auto-approves stories that pass
    both fact-check and bias detection — but NEVER auto-publishes.

    The HUMAN_APPROVAL_REQUIRED flag is checked by the orchestrator,
    not here. This function always records the decision.
    """
    summary = present_for_review(story_id, fact_check, bias)

    recommendation = summary["recommendation"]
    fc_status = summary["fact_check"]["overall_status"]
    bias_score = summary["bias"]["score"]

    # Auto-approve only clean stories in auto mode
    if auto_approve_pass and fc_status == "pass" and bias_score <= 3:
        decision = ReviewDecision(
            story_id=story_id,
            approved=True,
            reviewer_notes="Auto-approved (pass + low bias)",
            fact_check_status=fc_status,
            bias_score=bias_score,
        )
    else:
        # Interactive: print summary for human
        print("\n" + "=" * 60)
        print(f"REVIEW REQUIRED: {story_id}")
        print("=" * 60)
        print(f"\nFact-Check: {fc_status.upper()}")
        print(f"  Claims: {summary['fact_check']['claims_checked']} checked")
        print(f"  Verified: {summary['fact_check']['verified']}")
        print(f"  Unverified: {summary['fact_check']['unverified']}")
        print(f"  Contradicted: {summary['fact_check']['contradicted']}")
        print(f"  Summary: {summary['fact_check']['summary']}")
        print(f"\nBias Score: {bias_score}/10")
        print(f"  Issues: {summary['bias']['issues']}")
        if summary["bias"]["missing_perspectives"]:
            print(f"  Missing: {', '.join(summary['bias']['missing_perspectives'])}")
        print(f"  Summary: {summary['bias']['summary']}")
        print(f"\nRecommendation: {recommendation}")
        print()

        # Get human input
        while True:
            response = input("Approve? [y/n/skip]: ").strip().lower()
            if response in ("y", "yes"):
                approved = True
                break
            elif response in ("n", "no"):
                approved = False
                break
            elif response in ("s", "skip"):
                approved = False
                break
            print("Please enter y, n, or skip")

        notes = ""
        if not approved:
            notes = input("Rejection reason (optional): ").strip()

        decision = ReviewDecision(
            story_id=story_id,
            approved=approved,
            reviewer_notes=notes,
            fact_check_status=fc_status,
            bias_score=bias_score,
        )

    # Write decision
    output_path = selected_story_path(story_id, "review.json")
    write_json(output_path, decision)

    logger.info(
        "Review decision recorded",
        extra={
            "story_id": story_id,
            "approved": decision.approved,
            "recommendation": recommendation,
        },
    )

    return decision
