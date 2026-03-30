"""Tests for Pydantic data models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from src.models import (
    CaptionWord,
    IngestionResult,
    RawArticle,
    RunStatus,
    ScoredArticle,
    Script,
    ScriptBeat,
    StageState,
    StageStatus,
)


class TestRawArticle:
    def test_create_valid(self, sample_raw_article: RawArticle) -> None:
        assert sample_raw_article.id == "art-001"
        assert sample_raw_article.source_tier == 1

    def test_frozen_raises_on_mutation(self, sample_raw_article: RawArticle) -> None:
        with pytest.raises(ValidationError):
            sample_raw_article.title = "Modified"  # type: ignore[misc]

    def test_serialization_roundtrip(self, sample_raw_article: RawArticle) -> None:
        json_str = sample_raw_article.model_dump_json()
        restored = RawArticle.model_validate_json(json_str)
        assert restored == sample_raw_article

    def test_invalid_data_raises(self) -> None:
        with pytest.raises(ValidationError):
            RawArticle(id=123, title=None, url="not-valid")  # type: ignore[arg-type]


class TestScoredArticle:
    def test_score_bounds(self) -> None:
        with pytest.raises(ValidationError):
            ScoredArticle(
                id="x",
                title="x",
                url="x",
                source_name="x",
                novelty_score=11,  # out of 1-10 range
                complexity_score=5,
                virality_score=5,
            )

    def test_score_lower_bound(self) -> None:
        with pytest.raises(ValidationError):
            ScoredArticle(
                id="x",
                title="x",
                url="x",
                source_name="x",
                novelty_score=0,  # below minimum
                complexity_score=5,
                virality_score=5,
            )

    def test_valid_scores(self, sample_scored_article: ScoredArticle) -> None:
        assert sample_scored_article.novelty_score == 7
        assert sample_scored_article.composite_score == 7.05


class TestScript:
    def test_create_valid(self, sample_script: Script) -> None:
        assert sample_script.word_count == 148
        assert sample_script.beats.hook != ""
        assert sample_script.beats.cta != ""

    def test_frozen(self, sample_script: Script) -> None:
        with pytest.raises(ValidationError):
            sample_script.full_text = "changed"  # type: ignore[misc]

    def test_all_beats_present(self, sample_script: Script) -> None:
        beats = sample_script.beats
        assert beats.hook
        assert beats.context
        assert beats.explanation
        assert beats.implication
        assert beats.cta


class TestIngestionResult:
    def test_create_with_articles(
        self, sample_ingestion_result: IngestionResult
    ) -> None:
        assert len(sample_ingestion_result.articles) == 3
        assert sample_ingestion_result.stats.total_fetched == 10

    def test_serialization_roundtrip(
        self, sample_ingestion_result: IngestionResult
    ) -> None:
        json_str = sample_ingestion_result.model_dump_json()
        restored = IngestionResult.model_validate_json(json_str)
        assert len(restored.articles) == 3
        assert restored.run_id == "run-001"


class TestRunStatus:
    def test_create_empty(self) -> None:
        status = RunStatus(run_id="r1", date="2026-03-28")
        assert status.stages == {}
        assert status.completed_at is None

    def test_with_stages(self) -> None:
        status = RunStatus(
            run_id="r1",
            date="2026-03-28",
            stages={
                "ingestion": StageStatus(status=StageState.COMPLETED),
                "ranking": StageStatus(status=StageState.RUNNING),
            },
        )
        assert status.stages["ingestion"].status == StageState.COMPLETED
        assert status.stages["ranking"].status == StageState.RUNNING


class TestCaptionWord:
    def test_create(self) -> None:
        word = CaptionWord(text=" sanctions", start_ms=1200, end_ms=1800)
        assert word.text == " sanctions"
        assert word.start_ms == 1200

    def test_frozen(self) -> None:
        word = CaptionWord(text="test", start_ms=0, end_ms=100)
        with pytest.raises(ValidationError):
            word.text = "changed"  # type: ignore[misc]
