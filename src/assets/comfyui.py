"""ComfyUI / Flux.1-schnell AI image generation client.

Self-hosted on RTX 3080. Runs as local API server on localhost:8188.
Sequential GPU execution — never concurrent with faster-whisper.
No AI images of real named individuals (content policy).
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)


async def check_comfyui_available(
    comfyui_url: str = "http://localhost:8188",
) -> bool:
    """Check if ComfyUI server is reachable. Call at pipeline start for early warning."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{comfyui_url}/system_stats",
                timeout=5.0,
            )
            return response.status_code == 200
    except (httpx.RequestError, Exception):
        return False


async def generate_image(
    prompt: str,
    output_path: Path,
    comfyui_url: str = "http://localhost:8188",
    width: int = 1080,
    height: int = 1920,
    steps: int = 4,
    timeout: float = 60.0,
) -> Path | None:
    """Generate an AI image using ComfyUI with Flux.1-schnell.

    Returns output path on success, None on failure.
    Timeout: 60s. On timeout/failure, caller should fall back to stock images.

    CONTENT POLICY: Never include real named individuals in prompts.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Flux.1-schnell workflow — minimal steps, fast generation
    workflow = _build_flux_workflow(prompt, width, height, steps)

    try:
        async with httpx.AsyncClient() as client:
            # Queue the prompt
            response = await client.post(
                f"{comfyui_url}/prompt",
                json={"prompt": workflow},
                timeout=10.0,
            )
            response.raise_for_status()

            prompt_id = response.json().get("prompt_id")
            if not prompt_id:
                logger.error("ComfyUI returned no prompt_id")
                return None

            # Poll for completion
            image_data = await _wait_for_result(
                client, comfyui_url, prompt_id, timeout
            )

            if image_data is None:
                return None

            # Save image
            output_path.write_bytes(image_data)

            logger.info(
                "AI image generated",
                extra={
                    "prompt": prompt[:80],
                    "output": str(output_path),
                    "size": f"{width}x{height}",
                },
            )
            return output_path

    except asyncio.TimeoutError:
        logger.error(
            "ComfyUI image generation timed out",
            extra={"prompt": prompt[:80], "timeout": timeout},
        )
        return None

    except (httpx.RequestError, Exception) as e:
        logger.error(
            "ComfyUI image generation failed",
            extra={"prompt": prompt[:80], "error": str(e)},
        )
        return None


async def _wait_for_result(
    client: httpx.AsyncClient,
    comfyui_url: str,
    prompt_id: str,
    timeout: float,
) -> bytes | None:
    """Poll ComfyUI for prompt completion and retrieve the output image."""
    elapsed = 0.0
    poll_interval = 1.0

    while elapsed < timeout:
        try:
            response = await client.get(
                f"{comfyui_url}/history/{prompt_id}",
                timeout=5.0,
            )

            if response.status_code == 200:
                history = response.json()
                if prompt_id in history:
                    outputs = history[prompt_id].get("outputs", {})
                    # Find the first image output
                    for node_id, node_output in outputs.items():
                        images = node_output.get("images", [])
                        if images:
                            image_info = images[0]
                            filename = image_info.get("filename", "")
                            subfolder = image_info.get("subfolder", "")

                            # Download the image
                            img_response = await client.get(
                                f"{comfyui_url}/view",
                                params={
                                    "filename": filename,
                                    "subfolder": subfolder,
                                    "type": "output",
                                },
                                timeout=10.0,
                            )
                            if img_response.status_code == 200:
                                return img_response.content

        except (httpx.RequestError, Exception):
            pass

        await asyncio.sleep(poll_interval)
        elapsed += poll_interval

    return None


def _build_flux_workflow(
    prompt: str,
    width: int,
    height: int,
    steps: int,
) -> dict:
    """Build a minimal Flux.1-schnell ComfyUI workflow."""
    seed = int(uuid.uuid4().int % (2**32))

    return {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": steps,
                "cfg": 1.0,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
        },
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {
                "ckpt_name": "flux1-schnell-fp8.safetensors",
            },
        },
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {
                "width": width,
                "height": height,
                "batch_size": 1,
            },
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": prompt,
                "clip": ["4", 1],
            },
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": "",
                "clip": ["4", 1],
            },
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {
                "samples": ["3", 0],
                "vae": ["4", 2],
            },
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {
                "filename_prefix": "mm22",
                "images": ["8", 0],
            },
        },
    }
