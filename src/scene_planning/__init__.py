"""Scene planning module (legacy — not used by current pipeline).

The Video Director (src/director/) replaced template-based scene planning
with custom per-story Remotion compositions. This module is retained as a
potential fallback but is not called by the orchestrator.
"""

from src.scene_planning.plan import run_scene_planning

__all__ = ["run_scene_planning"]
