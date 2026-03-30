"""Centralized configuration loader.

Loads .env and sources.yaml, validates required env vars at startup.
"""

from __future__ import annotations

import os
from enum import Enum
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Project root is the parent of src/
PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")


class Phase(str, Enum):
    INGEST = "ingest"
    PHASE1 = "1"
    PHASE2 = "2"
    PHASE3 = "3"
    PHASE4 = "4"
    PHASE5 = "5"
    ALL = "all"


# --- Source configuration models (from sources.yaml) ---


class RssFeedConfig(BaseModel, frozen=True):
    name: str
    url: str
    tier: int
    category: str


class NewsApiConfig(BaseModel, frozen=True):
    enabled: bool = True
    queries: list[dict[str, str]] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    max_results_per_query: int = 20


class GdeltConfig(BaseModel, frozen=True):
    enabled: bool = True
    themes: list[str] = Field(default_factory=list)
    min_tone: float = -5.0
    max_articles: int = 30


class ScraperConfig(BaseModel, frozen=True):
    enabled: bool = True
    user_agent: str = ""  # Rotating UA via http_utils.random_user_agent()
    timeout_seconds: int = 10


class IngestionConfig(BaseModel, frozen=True):
    max_article_age_hours: int = 24
    dedup_title_threshold: int = 85
    min_article_length: int = 200


class SourcesConfig(BaseModel, frozen=True):
    rss_feeds: list[RssFeedConfig] = Field(default_factory=list)
    newsapi: NewsApiConfig = NewsApiConfig()
    gdelt: GdeltConfig = GdeltConfig()
    scraper: ScraperConfig = ScraperConfig()
    ingestion: IngestionConfig = IngestionConfig()


# --- Model routing (which Claude model to use per pipeline stage) ---


class ModelRouting(BaseModel, frozen=True):
    """Route pipeline stages to appropriate Claude models.

    opus: best reasoning, creative writing, nuanced analysis
    sonnet: good structured output, fast, cost-effective
    haiku: cheapest, fastest, simple tasks
    """

    ranking: str = "sonnet"
    research: str = "opus"
    evidence_planning: str = "sonnet"
    scripting: str = "opus"
    script_rewrite: str = "opus"
    fact_check: str = "opus"
    bias_detection: str = "opus"
    scene_planning: str = "sonnet"
    quality_review: str = "sonnet"


# --- Application settings (from .env) ---


class Settings(BaseModel, frozen=True):
    """Application settings loaded from environment variables.

    Only validates vars needed for the requested phase.
    """

    # News sources
    newsapi_key: str = ""
    gdelt_enabled: bool = True

    # Asset generation (Phase 3+)
    pexels_api_key: str = ""
    pixabay_api_key: str = ""
    comfyui_url: str = "http://localhost:8188"

    # Pipeline config
    max_stories_per_run: int = 5
    video_duration_seconds: int = 60
    script_max_words: int = 150
    human_approval_required: bool = True

    # Paths
    project_root: Path = PROJECT_ROOT
    data_dir: Path = Field(default_factory=lambda: PROJECT_ROOT / "data")
    config_dir: Path = Field(default_factory=lambda: PROJECT_ROOT / "config")
    prompts_dir: Path = Field(default_factory=lambda: PROJECT_ROOT / "config" / "prompts")

    # Sources config (loaded from yaml)
    sources: SourcesConfig = SourcesConfig()

    # Model routing
    models: ModelRouting = ModelRouting()


def _load_sources_config() -> SourcesConfig:
    """Load and parse config/sources.yaml."""
    sources_path = PROJECT_ROOT / "config" / "sources.yaml"
    if not sources_path.exists():
        return SourcesConfig()

    with open(sources_path, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    rss_feeds = [RssFeedConfig(**feed) for feed in raw.get("rss_feeds", [])]

    return SourcesConfig(
        rss_feeds=rss_feeds,
        newsapi=NewsApiConfig(**raw.get("newsapi", {})),
        gdelt=GdeltConfig(**raw.get("gdelt", {})),
        scraper=ScraperConfig(**raw.get("scraper", {})),
        ingestion=IngestionConfig(**raw.get("ingestion", {})),
    )


def _load_settings() -> Settings:
    """Load settings from environment variables and sources.yaml."""
    sources = _load_sources_config()

    return Settings(
        newsapi_key=os.environ.get("NEWSAPI_KEY", ""),
        gdelt_enabled=os.environ.get("GDELT_ENABLED", "true").lower() == "true",
        pexels_api_key=os.environ.get("PEXELS_API_KEY", ""),
        pixabay_api_key=os.environ.get("PIXABAY_API_KEY", ""),
        comfyui_url=os.environ.get("COMFYUI_URL", "http://localhost:8188"),
        max_stories_per_run=int(os.environ.get("MAX_STORIES_PER_RUN", "5")),
        video_duration_seconds=int(os.environ.get("VIDEO_DURATION_SECONDS", "60")),
        script_max_words=int(os.environ.get("SCRIPT_MAX_WORDS", "150")),
        human_approval_required=os.environ.get(
            "HUMAN_APPROVAL_REQUIRED", "true"
        ).lower() == "true",
        sources=sources,
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Get cached application settings. Call once at startup."""
    return _load_settings()


def validate_phase_requirements(settings: Settings, phase: Phase) -> list[str]:
    """Validate that required env vars are set for the given phase.

    Returns list of error messages. Empty list means all requirements met.
    """
    errors: list[str] = []

    if phase in (Phase.INGEST, Phase.PHASE1, Phase.ALL):
        if not settings.newsapi_key and settings.sources.newsapi.enabled:
            errors.append("NEWSAPI_KEY is required when NewsAPI is enabled")

    if phase in (Phase.PHASE3, Phase.ALL):
        if not settings.pexels_api_key:
            errors.append("PEXELS_API_KEY is required for Phase 3 (asset generation)")

    return errors
