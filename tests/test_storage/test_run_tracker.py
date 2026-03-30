"""Tests for pipeline run state tracking."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from src.models import StageState
from src.storage.run_tracker import RunTracker


class TestRunTracker:
    @pytest.fixture
    def tracker(self, tmp_path: Path) -> RunTracker:
        """Create a RunTracker that writes to a temp directory."""
        with patch("src.storage.run_tracker.run_status_path") as mock_path:
            mock_path.return_value = tmp_path / "runs" / "run-001" / "run_status.json"
            tracker = RunTracker("run-001", "2026-03-28")
        return tracker

    def test_start_new_run(self, tracker: RunTracker, tmp_path: Path) -> None:
        with patch("src.storage.run_tracker.run_status_path") as mock_path:
            mock_path.return_value = tmp_path / "runs" / "run-001" / "run_status.json"
            status = tracker.start_run()

        assert status.run_id == "run-001"
        assert status.date == "2026-03-28"
        assert status.stages == {}

    def test_start_and_complete_stage(
        self, tracker: RunTracker, tmp_path: Path
    ) -> None:
        with patch("src.storage.run_tracker.run_status_path") as mock_path:
            mock_path.return_value = tmp_path / "runs" / "run-001" / "run_status.json"
            tracker.start_run()
            tracker.start_stage("ingestion")

            assert tracker.status.stages["ingestion"].status == StageState.RUNNING

            tracker.complete_stage("ingestion")
            assert tracker.status.stages["ingestion"].status == StageState.COMPLETED
            assert tracker.status.stages["ingestion"].completed_at is not None

    def test_fail_stage(self, tracker: RunTracker, tmp_path: Path) -> None:
        with patch("src.storage.run_tracker.run_status_path") as mock_path:
            mock_path.return_value = tmp_path / "runs" / "run-001" / "run_status.json"
            tracker.start_run()
            tracker.start_stage("ranking")
            tracker.fail_stage("ranking", "Claude timeout")

            stage = tracker.status.stages["ranking"]
            assert stage.status == StageState.FAILED
            assert stage.error == "Claude timeout"

    def test_should_skip_completed_stage(
        self, tracker: RunTracker, tmp_path: Path
    ) -> None:
        with patch("src.storage.run_tracker.run_status_path") as mock_path:
            mock_path.return_value = tmp_path / "runs" / "run-001" / "run_status.json"
            tracker.start_run()
            tracker.start_stage("ingestion")
            tracker.complete_stage("ingestion")

            assert tracker.should_skip_stage("ingestion") is True
            assert tracker.should_skip_stage("ranking") is False

    def test_resume_existing_run(self, tmp_path: Path) -> None:
        status_path = tmp_path / "runs" / "run-001" / "run_status.json"

        # First run — complete ingestion
        with patch("src.storage.run_tracker.run_status_path", return_value=status_path):
            tracker1 = RunTracker("run-001", "2026-03-28")
            tracker1.start_run()
            tracker1.start_stage("ingestion")
            tracker1.complete_stage("ingestion")

        # Second run — should resume
        with patch("src.storage.run_tracker.run_status_path", return_value=status_path):
            tracker2 = RunTracker("run-001", "2026-03-28")
            tracker2.start_run()

            assert tracker2.should_skip_stage("ingestion") is True

    def test_record_prompt_hash(
        self, tracker: RunTracker, tmp_path: Path
    ) -> None:
        with patch("src.storage.run_tracker.run_status_path") as mock_path:
            mock_path.return_value = tmp_path / "runs" / "run-001" / "run_status.json"
            tracker.start_run()
            tracker.record_prompt_hash("ranking", "abc123def456")

            assert tracker.status.prompt_hashes["ranking"] == "abc123def456"

    def test_complete_run(self, tracker: RunTracker, tmp_path: Path) -> None:
        with patch("src.storage.run_tracker.run_status_path") as mock_path:
            mock_path.return_value = tmp_path / "runs" / "run-001" / "run_status.json"
            tracker.start_run()
            tracker.complete_run()

            assert tracker.status.completed_at is not None

    def test_access_status_before_start_raises(self, tracker: RunTracker) -> None:
        with pytest.raises(RuntimeError, match="not started"):
            _ = tracker.status
