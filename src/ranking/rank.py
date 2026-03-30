"""Story ranking via Claude Code.

Sends article summaries to Claude for scoring on novelty, complexity, and virality.
Recalculates composite scores server-side (never trust Claude's math).
"""

from __future__ import annotations

import logging
from pathlib import Path

from src.claude import invoke_claude_list, get_prompt_hash
from src.models import (
    IngestionResult,
    RankingResult,
    ScoredArticle,
)
from src.storage.json_store import ranked_path, read_json, write_json

logger = logging.getLogger(__name__)

# Composite score weights
NOVELTY_WEIGHT = 0.25
COMPLEXITY_WEIGHT = 0.40
VIRALITY_WEIGHT = 0.35


def compute_composite_score(article: ScoredArticle) -> float:
    """Recalculate composite score server-side."""
    return round(
        article.novelty_score * NOVELTY_WEIGHT
        + article.complexity_score * COMPLEXITY_WEIGHT
        + article.virality_score * VIRALITY_WEIGHT,
        2,
    )


async def run_ranking(
    run_id: str,
    date: str,
    ingestion_path: Path,
) -> Path:
    """Rank articles from ingestion output using Claude Code.

    1. Read ingestion result
    2. Prepare article summaries for Claude
    3. Invoke Claude with ranking prompt
    4. Recalculate composite scores server-side
    5. Write RankingResult to JSON

    Returns path to ranking output file.
    """
    # Read ingestion output
    ingestion = read_json(ingestion_path, IngestionResult)

    if not ingestion.articles:
        logger.warning("No articles to rank", extra={"run_id": run_id})
        result = RankingResult(run_id=run_id, date=date, scored_articles=[])
        output_path = ranked_path(date, run_id)
        write_json(output_path, result)
        return output_path

    # Prepare input for Claude — article summaries
    # Sort by content length (longest first) and take top 30 for ranking
    # This prevents timeout on large batches while keeping the best articles
    articles_to_rank = sorted(
        ingestion.articles,
        key=lambda a: len(a.content),
        reverse=True,
    )[:30]

    summaries = []
    for article in articles_to_rank:
        summaries.append(
            f"ID: {article.id}\n"
            f"Title: {article.title}\n"
            f"Source: {article.source_name} (Tier {article.source_tier})\n"
            f"Content: {article.content[:800]}\n"
        )

    input_data = (
        f"Rate the following {len(summaries)} articles.\n\n"
        + "\n---\n".join(summaries)
    )

    # Invoke Claude for ranking — returns JSON array of scored articles
    scored_articles = await invoke_claude_list(
        "ranking",
        input_data,
        ScoredArticle,
        timeout=300,
        model="opus",
    )

    # Build lookup from ingestion articles to enrich scored articles
    article_lookup = {a.id: a for a in ingestion.articles}

    # Recalculate composite scores server-side (never trust Claude's math)
    # Also enrich with original article data (url, source_name, content)
    recalculated: list[ScoredArticle] = []
    for article in scored_articles:
        correct_score = compute_composite_score(article)
        original = article_lookup.get(article.id)
        updates: dict = {"composite_score": correct_score}
        if original:
            updates["url"] = original.url
            updates["source_name"] = original.source_name
            updates["content"] = original.content
            if not article.title:
                updates["title"] = original.title
        recalculated.append(article.model_copy(update=updates))

    # Sort by composite score descending
    recalculated.sort(key=lambda a: a.composite_score, reverse=True)

    result = RankingResult(
        run_id=run_id,
        date=date,
        scored_articles=recalculated,
    )

    output_path = ranked_path(date, run_id)
    write_json(output_path, result)

    logger.info(
        "Ranking complete",
        extra={
            "run_id": run_id,
            "articles_ranked": len(recalculated),
            "top_score": recalculated[0].composite_score if recalculated else 0,
            "prompt_hash": get_prompt_hash("ranking"),
        },
    )

    return output_path
