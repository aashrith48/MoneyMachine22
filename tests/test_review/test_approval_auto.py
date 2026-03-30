"""Tests for approval gate auto-approve logic."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from src.models import BiasResult, FactCheckResult, ReviewStatus
from src.review.approval import request_approval


class TestAutoApprove:
    async def test_auto_approve_clean_story(self, tmp_path: Path) -> None:
        fc = FactCheckResult(
            story_id="test", overall_status=ReviewStatus.PASS,
            claims=[], summary="All good.",
        )
        bias = BiasResult(
            story_id="test", bias_score=2, summary="Balanced.",
        )

        with patch("src.review.approval.selected_story_path",
                    side_effect=lambda sid, f: tmp_path / "selected" / sid / f):
            (tmp_path / "selected" / "test").mkdir(parents=True)
            decision = await request_approval("test", fc, bias, auto_approve_pass=True)

        assert decision.approved is True
        assert "Auto-approved" in decision.reviewer_notes

    async def test_auto_approve_rejects_failed_fc(self, tmp_path: Path) -> None:
        fc = FactCheckResult(
            story_id="test", overall_status=ReviewStatus.FAIL,
            claims=[], summary="Failed.",
        )
        bias = BiasResult(
            story_id="test", bias_score=2, summary="OK.",
        )

        # Auto-approve should NOT auto-approve failed stories — goes to interactive
        # Since we can't do interactive in tests, mock input
        with patch("src.review.approval.selected_story_path",
                    side_effect=lambda sid, f: tmp_path / "selected" / sid / f):
            with patch("builtins.input", side_effect=["n", ""]):
                (tmp_path / "selected" / "test").mkdir(parents=True)
                decision = await request_approval("test", fc, bias, auto_approve_pass=True)

        assert decision.approved is False

    async def test_auto_approve_rejects_high_bias(self, tmp_path: Path) -> None:
        fc = FactCheckResult(
            story_id="test", overall_status=ReviewStatus.PASS,
            claims=[], summary="Passed.",
        )
        bias = BiasResult(
            story_id="test", bias_score=8, summary="Very biased.",
        )

        with patch("src.review.approval.selected_story_path",
                    side_effect=lambda sid, f: tmp_path / "selected" / sid / f):
            with patch("builtins.input", side_effect=["n", ""]):
                (tmp_path / "selected" / "test").mkdir(parents=True)
                decision = await request_approval("test", fc, bias, auto_approve_pass=True)

        assert decision.approved is False
