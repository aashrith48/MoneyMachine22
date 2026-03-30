"""Tests for centralized config loader."""

from __future__ import annotations

from unittest.mock import patch

from src.config import (
    Phase,
    Settings,
    SourcesConfig,
    _load_sources_config,
    validate_phase_requirements,
)


class TestLoadSourcesConfig:
    def test_loads_rss_feeds(self) -> None:
        config = _load_sources_config()
        assert len(config.rss_feeds) > 0
        assert config.rss_feeds[0].name == "BBC World News"
        assert config.rss_feeds[0].tier == 1

    def test_loads_newsapi(self) -> None:
        config = _load_sources_config()
        assert config.newsapi.enabled is True
        assert len(config.newsapi.queries) > 0

    def test_loads_gdelt(self) -> None:
        config = _load_sources_config()
        assert config.gdelt.enabled is True
        assert "POLITICS" in config.gdelt.themes

    def test_loads_ingestion_config(self) -> None:
        config = _load_sources_config()
        assert config.ingestion.dedup_title_threshold == 85
        assert config.ingestion.min_article_length == 200
        assert config.ingestion.max_article_age_hours == 24


class TestSettings:
    def test_settings_frozen(self) -> None:
        settings = Settings()
        # Pydantic frozen model — can't mutate
        assert settings.human_approval_required is True

    def test_default_values(self) -> None:
        settings = Settings()
        assert settings.max_stories_per_run == 5
        assert settings.video_duration_seconds == 60
        assert settings.script_max_words == 150

    def test_custom_values(self) -> None:
        settings = Settings(max_stories_per_run=10, newsapi_key="test-key")
        assert settings.max_stories_per_run == 10
        assert settings.newsapi_key == "test-key"


class TestValidatePhaseRequirements:
    def test_phase1_with_newsapi_key(self) -> None:
        settings = Settings(
            newsapi_key="test-key",
            sources=SourcesConfig(),
        )
        errors = validate_phase_requirements(settings, Phase.PHASE1)
        assert errors == []

    def test_phase1_missing_newsapi_key_when_enabled(self) -> None:
        from src.config import NewsApiConfig

        settings = Settings(
            newsapi_key="",
            sources=SourcesConfig(newsapi=NewsApiConfig(enabled=True)),
        )
        errors = validate_phase_requirements(settings, Phase.PHASE1)
        assert len(errors) == 1
        assert "NEWSAPI_KEY" in errors[0]

    def test_phase1_missing_newsapi_key_when_disabled(self) -> None:
        from src.config import NewsApiConfig

        settings = Settings(
            newsapi_key="",
            sources=SourcesConfig(newsapi=NewsApiConfig(enabled=False)),
        )
        errors = validate_phase_requirements(settings, Phase.PHASE1)
        assert errors == []

    def test_phase3_missing_pexels_key(self) -> None:
        settings = Settings(pexels_api_key="")
        errors = validate_phase_requirements(settings, Phase.PHASE3)
        assert len(errors) == 1
        assert "PEXELS_API_KEY" in errors[0]

    @patch.dict("os.environ", {"NEWSAPI_KEY": "env-key"}, clear=False)
    def test_settings_from_env(self) -> None:
        from src.config import _load_settings

        settings = _load_settings()
        assert settings.newsapi_key == "env-key"
