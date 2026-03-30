"""Pipeline run state tracking.

Tracks which stages completed/failed per run. Enables resume-from-failure
without re-running completed stages.
"""

from __future__ import annotations

import logging
from datetime import datetime

from src.models import RunStatus, StageState, StageStatus
from src.storage.json_store import read_json, run_status_path, write_json

logger = logging.getLogger(__name__)


class RunTracker:
    """Tracks pipeline run state via run_status.json."""

    def __init__(self, run_id: str, date: str) -> None:
        self._run_id = run_id
        self._date = date
        self._path = run_status_path(run_id)
        self._status: RunStatus | None = None

    @property
    def run_id(self) -> str:
        return self._run_id

    @property
    def status(self) -> RunStatus:
        if self._status is None:
            raise RuntimeError("Run not started. Call start_run() first.")
        return self._status

    def start_run(self) -> RunStatus:
        """Initialize a new run or load existing state for resume."""
        if self._path.exists():
            self._status = read_json(self._path, RunStatus)
            logger.info(
                "Resuming existing run",
                extra={"run_id": self._run_id, "stages": list(self._status.stages)},
            )
        else:
            self._status = RunStatus(
                run_id=self._run_id,
                date=self._date,
            )
            self._save()
            logger.info(
                "Started new run",
                extra={"run_id": self._run_id, "date": self._date},
            )
        return self._status

    def start_stage(self, stage_name: str) -> None:
        """Mark a stage as running."""
        now = datetime.now().isoformat()
        stages = dict(self.status.stages)
        stages[stage_name] = StageStatus(
            status=StageState.RUNNING,
            started_at=now,
        )
        self._status = self.status.model_copy(update={"stages": stages})
        self._save()
        logger.info(
            "Stage started",
            extra={"run_id": self._run_id, "stage": stage_name},
        )

    def complete_stage(self, stage_name: str) -> None:
        """Mark a stage as completed."""
        now = datetime.now().isoformat()
        stages = dict(self.status.stages)
        existing = stages.get(stage_name, StageStatus())
        stages[stage_name] = existing.model_copy(
            update={"status": StageState.COMPLETED, "completed_at": now}
        )
        self._status = self.status.model_copy(update={"stages": stages})
        self._save()
        logger.info(
            "Stage completed",
            extra={"run_id": self._run_id, "stage": stage_name},
        )

    def fail_stage(self, stage_name: str, error: str) -> None:
        """Mark a stage as failed."""
        now = datetime.now().isoformat()
        stages = dict(self.status.stages)
        existing = stages.get(stage_name, StageStatus())
        stages[stage_name] = existing.model_copy(
            update={
                "status": StageState.FAILED,
                "completed_at": now,
                "error": error,
            }
        )
        self._status = self.status.model_copy(update={"stages": stages})
        self._save()
        logger.error(
            "Stage failed",
            extra={
                "run_id": self._run_id,
                "stage": stage_name,
                "error": error,
            },
        )

    def should_skip_stage(self, stage_name: str) -> bool:
        """Check if a stage was already completed (for resume-from-failure)."""
        stage = self.status.stages.get(stage_name)
        if stage is None:
            return False
        return stage.status == StageState.COMPLETED

    def record_prompt_hash(self, prompt_name: str, prompt_hash: str) -> None:
        """Record a prompt file hash for reproducibility."""
        hashes = dict(self.status.prompt_hashes)
        hashes[prompt_name] = prompt_hash
        self._status = self.status.model_copy(update={"prompt_hashes": hashes})
        self._save()

    def complete_run(self) -> None:
        """Mark the entire run as completed."""
        now = datetime.now().isoformat()
        self._status = self.status.model_copy(update={"completed_at": now})
        self._save()
        logger.info(
            "Run completed",
            extra={"run_id": self._run_id},
        )

    def _save(self) -> None:
        """Persist current status to disk."""
        write_json(self._path, self.status)
