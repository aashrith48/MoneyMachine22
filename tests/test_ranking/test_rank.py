"""Tests for story ranking."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from src.models import IngestionResult, RankingResult, ScoredArticle
from src.ranking.rank import compute_composite_score, run_ranking


class TestCompositeScore:
    def test_calculation(self) -> None:
        article = ScoredArticle(
            id="x", title="x", url="x", source_name="x",
            novelty_score=8, complexity_score=9, virality_score=6,
        )
        score = compute_composite_score(article)
        # 8*0.25 + 9*0.40 + 6*0.35 = 2.0 + 3.6 + 2.1 = 7.7
        assert score == 7.7

    def test_all_tens(self) -> None:
        article = ScoredArticle(
            id="x", title="x", url="x", source_name="x",
            novelty_score=10, complexity_score=10, virality_score=10,
        )
        assert compute_composite_score(article) == 10.0

    def test_all_ones(self) -> None:
        article = ScoredArticle(
            id="x", title="x", url="x", source_name="x",
            novelty_score=1, complexity_score=1, virality_score=1,
        )
        assert compute_composite_score(article) == 1.0


class TestRunRanking:
    @patch("src.ranking.rank.invoke_claude_list")
    async def test_success(
        self,
        mock_claude: AsyncMock,
        sample_ingestion_result: IngestionResult,
        tmp_path: Path,
    ) -> None:
        # Write ingestion result
        ingestion_path = tmp_path / "articles.json"
        ingestion_path.write_text(
            sample_ingestion_result.model_dump_json(), encoding="utf-8"
        )

        # Mock Claude response — returns a list of ScoredArticle (not RankingResult)
        mock_claude.return_value = [
            ScoredArticle(
                id="art-001",
                title="EU Sanctions",
                novelty_score=8,
                complexity_score=9,
                virality_score=6,
                composite_score=0.0,
                angle="Energy sanctions impact",
            ),
        ]

        with patch("src.ranking.rank.ranked_path", return_value=tmp_path / "ranked.json"):
            result_path = await run_ranking("run-001", "2026-03-28", ingestion_path)

        assert result_path.exists()
        result = RankingResult.model_validate_json(
            result_path.read_text(encoding="utf-8")
        )
        # Score should be recalculated server-side
        assert result.scored_articles[0].composite_score == 7.7

    @patch("src.ranking.rank.invoke_claude_list")
    async def test_empty_articles(
        self,
        mock_claude: AsyncMock,
        tmp_path: Path,
    ) -> None:
        empty_ingestion = IngestionResult(
            run_id="run-001", date="2026-03-28", articles=[]
        )
        ingestion_path = tmp_path / "articles.json"
        ingestion_path.write_text(
            empty_ingestion.model_dump_json(), encoding="utf-8"
        )

        with patch("src.ranking.rank.ranked_path", return_value=tmp_path / "ranked.json"):
            result_path = await run_ranking("run-001", "2026-03-28", ingestion_path)

        result = RankingResult.model_validate_json(
            result_path.read_text(encoding="utf-8")
        )
        assert result.scored_articles == []
        mock_claude.assert_not_called()
