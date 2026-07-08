"""api_client.py — External API calls for multimedia: HuggingFace, Pollinations, Fal."""
import logging
import time
from pathlib import Path
from typing import Any
import requests
import config

# ── Logging ───────────────────────────────────────────────────────────────────
Path("logs").mkdir(exist_ok=True)
_fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
_fh  = logging.FileHandler("logs/application.log", encoding="utf-8")
_fh.setFormatter(_fmt)
_sh  = logging.StreamHandler()
_sh.setFormatter(_fmt)
logger = logging.getLogger("ai_content_engine")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    logger.addHandler(_fh)
    logger.addHandler(_sh)

RETRY_DELAYS = [1, 2, 4]


# ── Retry wrapper ─────────────────────────────────────────────────────────────

def retry_request(fn, *args, retries: int = 3, **kwargs) -> Any:
    """Retry fn(*args, **kwargs) with exponential backoff. Raises on final failure."""
    last_exc: Exception | None = None
    for attempt, delay in enumerate(RETRY_DELAYS[:retries], start=1):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            last_exc = exc
            logger.warning("Attempt %d/%d failed: %s", attempt, retries, exc)
            if attempt < retries:
                time.sleep(delay)
    raise last_exc  # type: ignore[misc]


# ── call_huggingface ───────────────────────────────────────────────────────────

def call_huggingface(prompt: str, model: str) -> dict:
    """
    POST to HuggingFace Inference API for image generation.
    Returns {"success": True, "data": bytes} | {"success": False, "error": str}.
    """
    url = config.HF_INFERENCE_URL.format(model=model)
    headers = {"Authorization": f"Bearer {config.HF_API_KEY}"}
    payload = {"inputs": prompt, "options": {"wait_for_model": True}}

    def _post() -> bytes:
        t0 = time.time()
        logger.debug("HuggingFace | model=%s", model)
        resp = requests.post(url, json=payload, headers=headers, timeout=120)
        logger.debug("HuggingFace | status=%d | latency=%.2fs", resp.status_code, time.time() - t0)
        if not resp.ok:
            logger.error("HuggingFace error | %s", resp.text[:300])
            resp.raise_for_status()
        if resp.content[:1] == b"{":
            raise ValueError(f"HF returned JSON error: {resp.text[:200]}")
        return resp.content

    try:
        return {"success": True, "data": retry_request(_post, retries=3)}
    except Exception as exc:
        logger.error("call_huggingface failed | model=%s | %s", model, exc)
        return {"success": False, "error": str(exc)}


# ── call_pollinations_image ────────────────────────────────────────────────────

def call_pollinations_image(prompt: str) -> dict:
    """
    GET image from Pollinations AI (fallback).
    Returns {"success": True, "data": bytes} | {"success": False, "error": str}.
    """
    encoded = requests.utils.quote(prompt[:500])
    url = config.POLLINATIONS_IMAGE_URL.format(prompt=encoded)
    logger.debug("Pollinations image | url=%s", url[:100])

    def _get() -> bytes:
        resp = requests.get(url, timeout=120)
        resp.raise_for_status()
        return resp.content

    try:
        return {"success": True, "data": retry_request(_get, retries=3)}
    except Exception as exc:
        logger.error("call_pollinations_image failed | %s", exc)
        return {"success": False, "error": str(exc)}


# ── call_fal ──────────────────────────────────────────────────────────────────

def call_fal(model: str, payload: dict) -> dict:
    """
    POST to fal.ai REST API (image-to-video).
    Returns {"success": True, "data": dict} | {"success": False, "error": str}.
    Requires FAL_KEY in env.
    """
    if not config.FAL_KEY:
        return {"success": False, "error": "FAL_KEY not set in .env"}

    url = f"https://queue.fal.run/{model}"
    headers = {
        "Authorization": f"Key {config.FAL_KEY}",
        "Content-Type": "application/json",
    }
    logger.debug("fal.ai | model=%s", model)

    try:
        # Submit job
        resp = requests.post(url, json=payload, headers=headers, timeout=30)
        if not resp.ok:
            logger.error("fal.ai submit error | %s", resp.text[:300])
            return {"success": False, "error": f"fal.ai submit {resp.status_code}: {resp.text[:200]}"}

        job = resp.json()
        request_id = job.get("request_id")
        if not request_id:
            return {"success": False, "error": "fal.ai: no request_id in response"}

        # Poll for result (max 3 minutes)
        status_url = f"https://queue.fal.run/{model}/requests/{request_id}/status"
        result_url = f"https://queue.fal.run/{model}/requests/{request_id}"
        deadline = time.time() + 180

        while time.time() < deadline:
            sr = requests.get(status_url, headers=headers, timeout=15)
            if not sr.ok:
                time.sleep(5)
                continue
            status = sr.json().get("status", "")
            logger.debug("fal.ai status | %s", status)
            if status == "COMPLETED":
                rr = requests.get(result_url, headers=headers, timeout=30)
                rr.raise_for_status()
                return {"success": True, "data": rr.json()}
            if status in ("FAILED", "CANCELLED"):
                return {"success": False, "error": f"fal.ai job {status}"}
            time.sleep(5)

        return {"success": False, "error": "fal.ai timed out after 3 minutes"}

    except Exception as exc:
        logger.error("call_fal failed | model=%s | %s", model, exc)
        return {"success": False, "error": str(exc)}