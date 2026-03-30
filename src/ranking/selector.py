"""Top-N story selection with slug generation.

Selects highest-scoring stories and creates per-story directories
in data/selected/{story_id}/.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path

from src.models import RankingResult, ScoredArticle, SelectedStory
from src.storage.json_store import (
    ranked_path,
    read_json,
    selected_story_dir,
    selected_story_path,
    write_json,
)

logger = logging.getLogger(__name__)


def generate_slug(title: str, max_length: int = 60) -> str:
    """Generate an ASCII-safe slug from a title.

    Handles non-ASCII characters (Arabic, accented European names)
    via NFKD normalization and ASCII transliteration.
    """
    # Normalize unicode to decomposed form, strip non-ASCII
    normalized = unicodedata.normalize("NFKD", title)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")

    # Lowercase, replace non-alphanumeric with hyphens
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower())
    slug = slug.strip("-")

    # Truncate to max length at word boundary
    if len(slug) > max_length:
        slug = slug[:max_length].rsplit("-", 1)[0]

    return slug or "untitled"


def _unique_slug(slug: str, existing_slugs: set[str]) -> str:
    """Ensure slug is unique by appending a suffix if needed."""
    if slug not in existing_slugs:
        return slug

    counter = 2
    while f"{slug}-{counter}" in existing_slugs:
        counter += 1
    return f"{slug}-{counter}"


async def select_top_stories(
    run_id: str,
    date: str,
    ranking_path: Path,
    max_stories: int = 5,
) -> list[Path]:
    """Select top-N stories from ranking output and create per-story directories.

    Returns list of story directory paths.
    """
    ranking = read_json(ranking_path, RankingResult)

    # Filter out articles with skip_reason, take top N
    eligible = [
        a for a in ranking.scored_articles
        if a.skip_reason is None
    ]
    selected = eligible[:max_stories]

    if not selected:
        logger.warning("No eligible stories to select", extra={"run_id": run_id})
        return []

    story_paths: list[Path] = []
    existing_slugs: set[str] = set()

    for article in selected:
        slug = generate_slug(article.title)
        slug = _unique_slug(slug, existing_slugs)
        existing_slugs.add(slug)

        story = SelectedStory(
            story_id=slug,
            slug=slug,
            title=article.title,
            url=article.url,
            source_name=article.source_name,
            content=article.content,
            angle=article.angle,
            composite_score=article.composite_score,
        )

        # Create story directory and write story.json
        story_dir = selected_story_dir(slug)
        story_dir.mkdir(parents=True, exist_ok=True)

        output_path = selected_story_path(slug, "story.json")
        write_json(output_path, story)

        story_paths.append(story_dir)

        logger.info(
            "Story selected",
            extra={
                "story_id": slug,
                "title": article.title[:80],
                "score": article.composite_score,
            },
        )

    logger.info(
        "Story selection complete",
        extra={
            "run_id": run_id,
            "selected": len(story_paths),
            "max_stories": max_stories,
        },
    )

    return story_paths
