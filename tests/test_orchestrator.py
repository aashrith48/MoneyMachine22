"""Tests for pipeline orchestrator."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from src.config import Phase
from src.orchestrator import parse_args, run_pipeline


class TestParseArgs:
    def test_phase_required(self) -> None:
        with pytest.raises(SystemExit):
            parse_args([])

    def test_phase1(self) -> None:
        args = parse_args(["--phase", "1"])
        assert args.phase == "1"
        assert args.story_id is None
        assert args.run_id is None

    def test_with_run_id(self) -> None:
        args = parse_args(["--phase", "ingest", "--run-id", "test-run"])
        assert args.run_id == "test-run"

    def test_with_story_id(self) -> None:
        args = parse_args(["--phase", "2", "--story-id", "eu-sanctions"])
        assert args.story_id == "eu-sanctions"

    def test_invalid_phase(self) -> None:
        with pytest.raises(SystemExit):
            parse_args(["--phase", "invalid"])


class TestRunPipeline:
    @patch("src.orchestrator.run_phase1")
    @patch("src.orchestrator.RunTracker")
    async def test_phase1_calls_run_phase1(
        self, mock_tracker_cls: AsyncMock, mock_phase1: AsyncMock
    ) -> None:
        mock_tracker = mock_tracker_cls.return_value
        mock_tracker.run_id = "run-001"
        mock_tracker.start_run.return_value = None
        mock_tracker.complete_run.return_value = None
        mock_tracker.status = AsyncMock()
        mock_tracker.status.date = "2026-03-28"

        from src.config import Settings
        settings = Settings()

        with patch("src.orchestrator.ensure_data_dirs"):
            await run_pipeline(Phase.PHASE1, "run-001", settings)

        mock_phase1.assert_called_once()

    @patch("src.orchestrator.RunTracker")
    async def test_ingest_phase(self, mock_tracker_cls: AsyncMock) -> None:
        mock_tracker = mock_tracker_cls.return_value
        mock_tracker.run_id = "run-001"
        mock_tracker.start_run.return_value = None
        mock_tracker.complete_run.return_value = None
        mock_tracker.should_skip_stage.return_value = False
        mock_tracker.start_stage.return_value = None
        mock_tracker.complete_stage.return_value = None
        mock_tracker.status = AsyncMock()
        mock_tracker.status.date = "2026-03-28"

        from src.config import Settings
        settings = Settings()

        import src.ingestion as ingestion_mod
        original = ingestion_mod.run_ingestion
        mock_ingest = AsyncMock(return_value="/tmp/test.json")
        ingestion_mod.run_ingestion = mock_ingest

        try:
            with patch("src.orchestrator.ensure_data_dirs"):
                await run_pipeline(Phase.INGEST, "run-001", settings)

            mock_ingest.assert_called_once()
        finally:
            ingestion_mod.run_ingestion = original
