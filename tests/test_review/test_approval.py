"""Tests for human approval gate."""

from __future__ import annotations

from src.models import (
    BiasResult,
    ClaimVerification,
    FactCheckResult,
    FactCheckStatus,
    ReviewStatus,
    Severity,
)
from src.review.approval import _get_recommendation, present_for_review


class TestGetRecommendation:
    def _make_fc(self, status: str, claims: list | None = None) -> FactCheckResult:
        return FactCheckResult(
            story_id="test",
            overall_status=status,
            claims=claims or [],
            summary="Test",
        )

    def _make_bias(self, score: int) -> BiasResult:
        return BiasResult(
            story_id="test",
            bias_score=score,
            summary="Test",
        )

    def test_pass_low_bias_approves(self) -> None:
        rec = _get_recommendation(self._make_fc("pass"), self._make_bias(2))
        assert "APPROVE" in rec

    def test_fail_rejects(self) -> None:
        rec = _get_recommendation(self._make_fc("fail"), self._make_bias(2))
        assert "REJECT" in rec

    def test_high_bias_rejects(self) -> None:
        rec = _get_recommendation(self._make_fc("pass"), self._make_bias(8))
        assert "REJECT" in rec

    def test_warn_plus_moderate_bias_revise(self) -> None:
        rec = _get_recommendation(self._make_fc("warn"), self._make_bias(5))
        assert "REVISE" in rec

    def test_warn_low_bias_review(self) -> None:
        rec = _get_recommendation(self._make_fc("warn"), self._make_bias(2))
        assert "REVIEW CAREFULLY" in rec

    def test_pass_moderate_bias_review(self) -> None:
        rec = _get_recommendation(self._make_fc("pass"), self._make_bias(5))
        assert "REVIEW CAREFULLY" in rec


class TestPresentForReview:
    def test_summary_structure(self) -> None:
        fc = FactCheckResult(
            story_id="test",
            overall_status=ReviewStatus.PASS,
            claims=[
                ClaimVerification(claim="A", status=FactCheckStatus.VERIFIED, severity=Severity.LOW),
                ClaimVerification(claim="B", status=FactCheckStatus.UNVERIFIED, severity=Severity.MEDIUM),
            ],
            summary="Mostly verified.",
        )
        bias = BiasResult(
            story_id="test", bias_score=3,
            flagged_items=[], missing_perspectives=["Other side"],
            summary="Acceptable.",
        )

        summary = present_for_review("test", fc, bias)

        assert summary["story_id"] == "test"
        assert summary["fact_check"]["verified"] == 1
        assert summary["fact_check"]["unverified"] == 1
        assert summary["bias"]["score"] == 3
        assert "Other side" in summary["bias"]["missing_perspectives"]
        assert "APPROVE" in summary["recommendation"]
