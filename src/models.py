"""Pydantic data models for all pipeline stages.

All models use frozen=True for immutability. Stage models are self-contained
(flat JSON) — each stage's output includes all fields needed by downstream stages.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


# --- Enums ---


class SceneType(str, Enum):
    TITLE_CARD = "TITLE_CARD"
    MAP_HIGHLIGHT = "MAP_HIGHLIGHT"
    DATA_CHART = "DATA_CHART"
    TIMELINE = "TIMELINE"
    COMPARISON = "COMPARISON"
    QUOTE_CARD = "QUOTE_CARD"
    KINETIC_TEXT = "KINETIC_TEXT"
    PHOTO_MONTAGE = "PHOTO_MONTAGE"
    ANIMATED_COUNTER = "ANIMATED_COUNTER"


class FactCheckStatus(str, Enum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    CONTRADICTED = "contradicted"
    EXAGGERATED = "exaggerated"


class ReviewStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class StageState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


# --- Ingestion models ---


class RawArticle(BaseModel, frozen=True):
    id: str
    title: str
    url: str
    source_name: str
    source_tier: int = 2
    published_at: str = ""
    content: str = ""
    category: str = ""
    fetched_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class SourceError(BaseModel, frozen=True):
    source_name: str
    error_type: str
    message: str


class IngestionStats(BaseModel, frozen=True):
    total_fetched: int = 0
    after_dedup: int = 0
    after_filtering: int = 0
    sources_succeeded: int = 0
    sources_failed: int = 0


class IngestionResult(BaseModel, frozen=True):
    run_id: str
    date: str
    articles: list[RawArticle] = Field(default_factory=list)
    source_errors: list[SourceError] = Field(default_factory=list)
    stats: IngestionStats = IngestionStats()


# --- Ranking models ---


class ScoredArticle(BaseModel, frozen=True):
    id: str
    title: str = ""
    url: str = ""
    source_name: str = ""
    content: str = ""
    novelty_score: int = Field(ge=1, le=10)
    complexity_score: int = Field(ge=1, le=10)
    virality_score: int = Field(ge=1, le=10)
    composite_score: float = 0.0
    angle: str | None = ""
    skip_reason: str | None = None


class RankingResult(BaseModel, frozen=True):
    run_id: str
    date: str
    scored_articles: list[ScoredArticle] = Field(default_factory=list)


# --- Scripting models ---


class ScriptBeat(BaseModel, frozen=True):
    hook: str = ""
    context: str = ""
    explanation: str = ""
    implication: str = ""
    cta: str = ""


class Script(BaseModel, frozen=True):
    story_id: str
    full_text: str = ""
    word_count: int = 0
    estimated_duration_seconds: float = 0.0
    key_terms: list[str] = Field(default_factory=list)
    sources_used: list[str] = Field(default_factory=list)
    beats: ScriptBeat = ScriptBeat()


class ScriptResult(BaseModel, frozen=True):
    run_id: str
    story_id: str
    script: Script


# --- Scene Planning models ---


class Scene(BaseModel, frozen=True):
    scene_number: int
    type: SceneType | str  # Accept string from Claude, SceneType internally
    start_seconds: float
    duration_seconds: float
    script_text: str = ""
    text_overlay: str = ""
    visual_description: str = ""
    data_points: dict[str, object] | list | None = None
    stock_search_query: str | None = None
    map_region: str | None = None
    transition_type: str = "fade"


class ScenesPlan(BaseModel, frozen=True):
    run_id: str
    story_id: str
    total_duration_seconds: float
    scenes: list[Scene] = Field(default_factory=list)


# --- Review models ---


class ClaimVerification(BaseModel, frozen=True):
    """Matches Claude's fact-check response format."""

    # Claude returns 'claim_text' per the prompt; accept both 'claim' and 'claim_text'
    claim: str = Field(default="", alias="claim_text")
    status: FactCheckStatus
    severity: Severity = Severity.LOW
    source_evidence: str | None = ""
    source_name: str | None = ""
    suggested_correction: str | None = None

    model_config = {"populate_by_name": True}


class FactCheckResult(BaseModel, frozen=True):
    story_id: str = ""  # Set by pipeline, not Claude
    overall_status: ReviewStatus | str
    claims: list[ClaimVerification] = Field(default_factory=list)
    summary: str = ""


class BiasIssue(BaseModel, frozen=True):
    """Matches Claude's bias detection response format."""

    issue_type: str = Field(default="", alias="type")
    original_text: str = ""
    description: str = Field(default="", alias="explanation")
    severity: Severity = Severity.LOW
    suggestion: str = ""

    model_config = {"populate_by_name": True}


class BiasResult(BaseModel, frozen=True):
    story_id: str = ""  # Set by pipeline, not Claude
    bias_score: int = Field(ge=1, le=10)
    flagged_items: list[BiasIssue] = Field(default_factory=list)
    missing_perspectives: list[str] = Field(default_factory=list)
    summary: str = ""


# --- Pipeline run tracking ---


class StageStatus(BaseModel, frozen=True):
    status: StageState = StageState.PENDING
    started_at: str | None = None
    completed_at: str | None = None
    error: str | None = None


class RunStatus(BaseModel, frozen=True):
    run_id: str
    date: str
    stages: dict[str, StageStatus] = Field(default_factory=dict)
    started_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    completed_at: str | None = None
    prompt_hashes: dict[str, str] = Field(default_factory=dict)


# --- Story selection ---


class SelectedStory(BaseModel, frozen=True):
    story_id: str
    slug: str
    title: str
    url: str
    source_name: str
    content: str = ""
    angle: str = ""
    composite_score: float = 0.0


# --- Research models ---


class Statistic(BaseModel, frozen=True):
    label: str
    value: str
    source: str = ""
    context: str = ""


class TimelineEvent(BaseModel, frozen=True):
    date: str
    description: str
    source: str = ""


class ComparisonItem(BaseModel, frozen=True):
    label: str
    value: str
    subtitle: str = ""


class ComparisonPair(BaseModel, frozen=True):
    topic: str = ""
    side_a: ComparisonItem = ComparisonItem(label="", value="")
    side_b: ComparisonItem = ComparisonItem(label="", value="")


class GeoReference(BaseModel, frozen=True):
    region: str
    relevance: str = ""


class KeyQuote(BaseModel, frozen=True):
    text: str
    speaker: str = ""
    context: str = ""
    source: str = ""


class ResearchBundle(BaseModel, frozen=True):
    story_id: str = ""
    statistics: list[Statistic] = Field(default_factory=list)
    timeline: list[TimelineEvent] = Field(default_factory=list)
    comparisons: list[ComparisonPair] = Field(default_factory=list)
    geo_references: list[GeoReference] = Field(default_factory=list)
    key_quotes: list[KeyQuote] = Field(default_factory=list)
    additional_context: str = ""


# --- Visual Evidence models ---


class VisualEvidence(BaseModel, frozen=True):
    """A single piece of visual evidence captured for a story."""

    evidence_id: str = ""
    evidence_type: str = ""  # article_screenshot, chart, map, photo, social_post, ai_image
    file_path: str = ""
    source_url: str = ""
    description: str = ""
    relevance: str = ""  # which script beat or topic this supports
    attribution: str = ""  # source credit for fair use


class VisualEvidenceManifest(BaseModel, frozen=True):
    """All visual evidence gathered for a story."""

    story_id: str = ""
    evidence: list[VisualEvidence] = Field(default_factory=list)
    capture_errors: list[str] = Field(default_factory=list)


# --- Caption / TTS models (Phase 2) ---


class CaptionWord(BaseModel, frozen=True):
    text: str
    start_ms: int
    end_ms: int
