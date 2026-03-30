"""Shared test fixtures for all test modules."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.models import (
    IngestionResult,
    IngestionStats,
    RawArticle,
    RankingResult,
    Script,
    ScriptBeat,
    ScriptResult,
    ScoredArticle,
    SelectedStory,
)


@pytest.fixture
def sample_raw_article() -> RawArticle:
    return RawArticle(
        id="art-001",
        title="EU Imposes New Sanctions on Russia Over Energy Dispute",
        url="https://example.com/eu-sanctions",
        source_name="BBC World News",
        source_tier=1,
        published_at="2026-03-28T10:00:00Z",
        content="The European Union announced a new round of sanctions targeting "
        "Russian energy exports, marking a significant escalation in the "
        "ongoing dispute over gas supplies to Eastern Europe. Officials "
        "said the measures would take effect immediately.",
        category="world",
        fetched_at="2026-03-28T12:00:00Z",
    )


@pytest.fixture
def sample_raw_articles(sample_raw_article: RawArticle) -> list[RawArticle]:
    return [
        sample_raw_article,
        RawArticle(
            id="art-002",
            title="NATO Expands Arctic Military Presence",
            url="https://example.com/nato-arctic",
            source_name="Al Jazeera",
            source_tier=1,
            published_at="2026-03-28T09:00:00Z",
            content="NATO has announced plans to significantly expand its military "
            "presence in the Arctic region, deploying additional forces to "
            "northern Norway and establishing new monitoring stations.",
            category="world",
            fetched_at="2026-03-28T12:00:00Z",
        ),
        RawArticle(
            id="art-003",
            title="China-Taiwan Trade Tensions Escalate",
            url="https://example.com/china-taiwan",
            source_name="NPR World",
            source_tier=1,
            published_at="2026-03-28T08:00:00Z",
            content="Trade tensions between China and Taiwan have reached new heights "
            "as Beijing imposed additional restrictions on semiconductor "
            "exports, prompting warnings from international observers.",
            category="world",
            fetched_at="2026-03-28T12:00:00Z",
        ),
    ]


@pytest.fixture
def sample_ingestion_result(
    sample_raw_articles: list[RawArticle],
) -> IngestionResult:
    return IngestionResult(
        run_id="run-001",
        date="2026-03-28",
        articles=sample_raw_articles,
        stats=IngestionStats(
            total_fetched=10,
            after_dedup=5,
            after_filtering=3,
            sources_succeeded=4,
            sources_failed=1,
        ),
    )


@pytest.fixture
def sample_scored_article() -> ScoredArticle:
    return ScoredArticle(
        id="art-001",
        title="EU Imposes New Sanctions on Russia Over Energy Dispute",
        url="https://example.com/eu-sanctions",
        source_name="BBC World News",
        content="The European Union announced a new round of sanctions...",
        novelty_score=7,
        complexity_score=8,
        virality_score=6,
        composite_score=7.05,
        angle="Breaking down why EU energy sanctions matter for global gas prices",
    )


@pytest.fixture
def sample_ranking_result(sample_scored_article: ScoredArticle) -> RankingResult:
    return RankingResult(
        run_id="run-001",
        date="2026-03-28",
        scored_articles=[sample_scored_article],
    )


@pytest.fixture
def sample_script() -> Script:
    return Script(
        story_id="eu-sanctions-russia",
        full_text=(
            "The EU just dropped its biggest sanctions package yet. "
            "For months, Europe has been locked in a standoff with Russia over gas supplies. "
            "The new sanctions target Russian energy exports directly, freezing assets of "
            "major oil companies and banning new pipeline contracts. Think of it like cutting "
            "off a country's economic oxygen supply. Eastern European nations, most dependent "
            "on Russian gas, will feel the pinch first, but the ripple effects could reshape "
            "global energy markets for years. "
            "Gas prices are already climbing. "
            "Follow for more breakdowns like this."
        ),
        word_count=148,
        estimated_duration_seconds=54.8,
        key_terms=["sanctions", "energy", "Russia", "EU", "gas prices"],
        sources_used=["https://example.com/eu-sanctions"],
        beats=ScriptBeat(
            hook="The EU just dropped its biggest sanctions package yet.",
            context="For months, Europe has been locked in a standoff with Russia over gas supplies.",
            explanation=(
                "The new sanctions target Russian energy exports directly, freezing assets of "
                "major oil companies and banning new pipeline contracts. Think of it like cutting "
                "off a country's economic oxygen supply. Eastern European nations, most dependent "
                "on Russian gas, will feel the pinch first, but the ripple effects could reshape "
                "global energy markets for years."
            ),
            implication="Gas prices are already climbing.",
            cta="Follow for more breakdowns like this.",
        ),
    )


@pytest.fixture
def sample_script_result(sample_script: Script) -> ScriptResult:
    return ScriptResult(
        run_id="run-001",
        story_id="eu-sanctions-russia",
        script=sample_script,
    )


@pytest.fixture
def sample_selected_story() -> SelectedStory:
    return SelectedStory(
        story_id="eu-sanctions-russia",
        slug="eu-sanctions-russia",
        title="EU Imposes New Sanctions on Russia Over Energy Dispute",
        url="https://example.com/eu-sanctions",
        source_name="BBC World News",
        content="The European Union announced a new round of sanctions...",
        angle="Breaking down why EU energy sanctions matter for global gas prices",
        composite_score=7.05,
    )


@pytest.fixture
def tmp_data_dir(tmp_path: Path) -> Path:
    """Create a temporary data directory structure."""
    for subdir in ("raw", "ranked", "selected", "published", "runs"):
        (tmp_path / subdir).mkdir()
    return tmp_path
