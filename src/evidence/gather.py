"""Visual evidence gathering stage.

Uses Claude (with WebSearch) to identify visual evidence URLs,
then Playwright to capture screenshots of articles, charts, maps, photos.

Pipeline position: runs AFTER research, BEFORE scripting.
Evidence manifest feeds into scene planning so scenes are designed
around real visual artifacts, not synthetic backgrounds.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from pathlib import Path

import httpx
from playwright.async_api import async_playwright

from src.ingestion.http_utils import random_user_agent
from src.claude import (
    ClaudeInvocationError,
    _load_prompt,
    _hash_prompt,
    _strip_markdown_code_blocks,
    _extract_json,
)
from src.models import (
    ResearchBundle,
    SelectedStory,
    VisualEvidence,
    VisualEvidenceManifest,
)
from src.storage.json_store import read_json, selected_story_path, write_json

logger = logging.getLogger(__name__)


# --- Evidence planning (Claude identifies what to capture) ---


async def _plan_evidence(
    story: SelectedStory,
    research: ResearchBundle | None,
) -> list[dict]:
    """Ask Claude to identify the best visual evidence URLs for this story."""
    prompt_text = _load_prompt("evidence_planning")

    input_data = (
        f"{prompt_text}\n\n---\n\n"
        f"STORY:\n"
        f"Title: {story.title}\n"
        f"Source: {story.source_name}\n"
        f"URL: {story.url}\n"
        f"Angle: {story.angle}\n\n"
        f"ARTICLE:\n{story.content[:3000]}\n"
    )

    if research:
        if research.statistics:
            stats = [{"label": s.label, "value": s.value} for s in research.statistics[:5]]
            input_data += f"\nKey statistics to find charts for: {json.dumps(stats)}\n"
        if research.geo_references:
            regions = [g.region for g in research.geo_references]
            input_data += f"Geographic regions to find maps for: {', '.join(regions)}\n"
        if research.key_quotes:
            speakers = [q.speaker for q in research.key_quotes[:3]]
            input_data += f"Key figures to find social posts from: {', '.join(speakers)}\n"

    input_data += "\nUse web search to find the BEST URLs for visual evidence. Return ONLY the JSON."

    cmd = [
        "claude",
        "--print",
        "--output-format", "json",
        "--model", "sonnet",
        "--allowed-tools", "WebSearch", "WebFetch",
        "-p", input_data,
    ]

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    stdout, stderr = await asyncio.wait_for(
        process.communicate(),
        timeout=180.0,
    )

    if process.returncode != 0:
        raise ClaudeInvocationError(
            f"Evidence planning failed: {stderr.decode('utf-8', errors='replace')[:200]}"
        )

    raw = stdout.decode("utf-8").strip()
    data = json.loads(raw)

    if isinstance(data, dict) and "result" in data:
        if data.get("is_error"):
            raise ClaudeInvocationError(f"Claude error: {data.get('result', '')[:200]}")
        result_text = data["result"]
        if isinstance(result_text, str):
            cleaned = _strip_markdown_code_blocks(result_text)
            try:
                data = json.loads(cleaned)
            except json.JSONDecodeError:
                data = _extract_json(cleaned)

    if isinstance(data, list):
        plan = data
    else:
        plan = data.get("evidence_plan", [])

    logger.info(
        "Evidence plan created",
        extra={"items": len(plan)},
    )
    return plan


# --- Screenshot capture (Playwright) ---


async def _capture_screenshot_with_context(
    browser_context,
    url: str,
    output_path: Path,
    wait_seconds: float = 3.0,
    full_page: bool = False,
) -> Path | None:
    """Capture a screenshot using an existing browser context (reuses browser)."""
    try:
        page = await browser_context.new_page()

        # Navigate with timeout
        await page.goto(url, wait_until="domcontentloaded", timeout=15000)

        # Wait for content to render
        await page.wait_for_timeout(int(wait_seconds * 1000))

        # Dismiss cookie banners / popups (best effort)
        for selector in [
            "button:has-text('Accept')",
            "button:has-text('Accept All')",
            "button:has-text('I Agree')",
            "button:has-text('Close')",
            "[class*='cookie'] button",
            "[id*='cookie'] button",
        ]:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible(timeout=1000):
                    await btn.click()
                    await page.wait_for_timeout(500)
                    break
            except Exception:
                continue

        # Capture
        output_path.parent.mkdir(parents=True, exist_ok=True)
        await page.screenshot(
            path=str(output_path),
            full_page=full_page,
            type="png",
        )

        await page.close()  # Close page but keep browser alive

        logger.info(
            "Screenshot captured",
            extra={"url": url[:80], "output": str(output_path)},
        )
        return output_path

    except Exception as e:
        logger.warning(
            "Screenshot capture failed",
            extra={"url": url[:80], "error": str(e)},
        )
        return None


# --- Image download (for direct image URLs) ---


async def _download_image(
    url: str,
    output_path: Path,
) -> Path | None:
    """Download an image directly from a URL."""
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)

        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                timeout=15.0,
                follow_redirects=True,
                headers={"User-Agent": random_user_agent()},
            )
            response.raise_for_status()

            # Verify it's an image
            content_type = response.headers.get("content-type", "")
            if "image" not in content_type and not url.endswith(
                (".png", ".jpg", ".jpeg", ".webp", ".gif")
            ):
                logger.warning(
                    "URL is not an image",
                    extra={"url": url[:80], "content_type": content_type},
                )
                return None

            output_path.write_bytes(response.content)
            return output_path

    except Exception as e:
        logger.warning(
            "Image download failed",
            extra={"url": url[:80], "error": str(e)},
        )
        return None


# --- Extract images from article HTML ---


async def _extract_article_images(
    article_url: str,
    output_dir: Path,
    max_images: int = 3,
) -> list[tuple[Path, str]]:
    """Extract and download embedded images from an article page."""
    results: list[tuple[Path, str]] = []

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(article_url, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)

            # Find article images (skip tiny icons, ads, logos)
            images = await page.evaluate("""
                () => {
                    const imgs = document.querySelectorAll('article img, .article-body img, main img, [class*="content"] img');
                    const results = [];
                    for (const img of imgs) {
                        const src = img.src || img.dataset.src || '';
                        const width = img.naturalWidth || img.width || 0;
                        const height = img.naturalHeight || img.height || 0;
                        const alt = img.alt || '';
                        if (src && width > 200 && height > 150 && !src.includes('logo') && !src.includes('icon')) {
                            results.push({src, alt, width, height});
                        }
                    }
                    return results.slice(0, 5);
                }
            """)

            await browser.close()

            # Download the best images
            output_dir.mkdir(parents=True, exist_ok=True)
            for i, img in enumerate(images[:max_images]):
                filename = f"article_photo_{i:02d}.png"
                path = output_dir / filename
                downloaded = await _download_image(img["src"], path)
                if downloaded:
                    results.append((downloaded, img.get("alt", "")))

    except Exception as e:
        logger.warning(
            "Article image extraction failed",
            extra={"url": article_url[:80], "error": str(e)},
        )

    return results


# --- Main evidence gathering function ---


async def gather_evidence(
    run_id: str,
    story_id: str,
    research: ResearchBundle | None = None,
) -> VisualEvidenceManifest:
    """Gather visual evidence for a story.

    1. Claude identifies best URLs for screenshots, charts, maps, photos
    2. Playwright captures screenshots of each URL
    3. Extract embedded images from the source article
    4. Returns VisualEvidenceManifest with all captured evidence

    On failure, returns empty manifest (graceful degradation).
    """
    story_path = selected_story_path(story_id, "story.json")
    story = read_json(story_path, SelectedStory)

    evidence_dir = selected_story_path(story_id, "evidence")
    evidence_dir.mkdir(parents=True, exist_ok=True)

    evidence_items: list[VisualEvidence] = []
    errors: list[str] = []

    # Step 1: Ask Claude to plan evidence gathering
    try:
        plan = await _plan_evidence(story, research)
    except Exception as e:
        logger.warning(
            "Evidence planning failed — capturing article screenshot only",
            extra={"story_id": story_id, "error": str(e)},
        )
        plan = [
            {
                "evidence_type": "article_screenshot",
                "url": story.url,
                "description": f"Source article: {story.title}",
                "relevance": "hook",
                "capture_instructions": "headline and top section",
                "attribution": story.source_name,
            }
        ]

    # Step 2: Launch ONE browser, capture all evidence (reuse browser context)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            viewport={"width": 1080, "height": 1920},
            device_scale_factor=2,
        )

        for i, item in enumerate(plan):
            url = item.get("url", "")
            evidence_type = item.get("evidence_type", "article_screenshot")
            description = item.get("description", "")
            attribution = item.get("attribution", "")
            relevance = item.get("relevance", "")

            if not url:
                continue

            eid = f"ev_{i:02d}"
            filename = f"{eid}_{evidence_type}.png"
            output_path = evidence_dir / filename

            # Choose capture method based on type
            if evidence_type == "photo" and any(
                url.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif")
            ):
                result = await _download_image(url, output_path)
            else:
                result = await _capture_screenshot_with_context(
                    context, url, output_path
                )

            if result:
                evidence_items.append(
                    VisualEvidence(
                        evidence_id=eid,
                        evidence_type=evidence_type,
                        file_path=str(result),
                        source_url=url,
                        description=description,
                        relevance=relevance,
                        attribution=attribution,
                    )
                )
            else:
                errors.append(f"Failed to capture {evidence_type}: {url[:80]}")

        # Step 3: Extract embedded images from source article (reuse browser)
        try:
            page = await context.new_page()
            await page.goto(story.url, wait_until="domcontentloaded", timeout=15000)
            await page.wait_for_timeout(2000)

            images = await page.evaluate("""
                () => {
                    const imgs = document.querySelectorAll('article img, .article-body img, main img, [class*="content"] img');
                    const results = [];
                    for (const img of imgs) {
                        const src = img.src || img.dataset.src || '';
                        const width = img.naturalWidth || img.width || 0;
                        const height = img.naturalHeight || img.height || 0;
                        const alt = img.alt || '';
                        if (src && width > 200 && height > 150 && !src.includes('logo') && !src.includes('icon')) {
                            results.push({src, alt, width, height});
                        }
                    }
                    return results.slice(0, 3);
                }
            """)
            await page.close()

            for j, img in enumerate(images):
                img_path = evidence_dir / f"article_photo_{j:02d}.png"
                downloaded = await _download_image(img["src"], img_path)
                if downloaded:
                    evidence_items.append(
                        VisualEvidence(
                            evidence_id=f"article_img_{j:02d}",
                            evidence_type="photo",
                            file_path=str(downloaded),
                            source_url=story.url,
                            description=img.get("alt", "") or f"Photo from {story.source_name}",
                            relevance="context",
                            attribution=story.source_name,
                        )
                    )
        except Exception as e:
            logger.warning("Article image extraction failed", extra={"error": str(e)})

        await browser.close()

    # Remove old _extract_article_images call — now inline above
    # Build and save manifest
    manifest = VisualEvidenceManifest(
        story_id=story_id,
        evidence=evidence_items,
        capture_errors=errors,
    )

    output_path = selected_story_path(story_id, "evidence_manifest.json")
    write_json(output_path, manifest)

    logger.info(
        "Evidence gathering complete",
        extra={
            "story_id": story_id,
            "total_evidence": len(evidence_items),
            "screenshots": sum(1 for e in evidence_items if e.evidence_type == "article_screenshot"),
            "charts": sum(1 for e in evidence_items if e.evidence_type == "chart"),
            "maps": sum(1 for e in evidence_items if e.evidence_type == "map"),
            "photos": sum(1 for e in evidence_items if e.evidence_type == "photo"),
            "errors": len(errors),
        },
    )

    return manifest
