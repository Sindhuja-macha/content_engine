"""openrouter_client.py
Resilient text-generation client with a 4-tier fallback chain:
  1. OpenRouter  — cycles through multiple free models on 429
  2. Gemini      — cycles through valid model IDs, skips 429/404 immediately
  3. Pollinations — zero-key GET fallback with retry
  4. (caller handles full failure gracefully — no crash)
"""
import time
import logging
import os
import requests
import config

log = logging.getLogger(__name__)

_CHAT_URL  = "https://openrouter.ai/api/v1/chat/completions"
_RETRY_WAIT = 1   # seconds between retries within a single provider

# ── OpenRouter free model rotation — ordered by reliability ──────────────────
# On 429 from one model the client automatically moves to the next.
_OPENROUTER_MODELS = [
    "google/gemini-2.5-flash:free",          # highest quality, try first
    "qwen/qwen-2.5-72b-instruct:free",       # reliable fallback
    "meta-llama/llama-3.3-70b-instruct:free",
    "mistralai/mistral-nemo:free",
    "qwen/qwen-2-7b-instruct:free",
    "microsoft/phi-3-mini-128k-instruct:free",
]

# ── Gemini: only models confirmed valid via ListModels as of July 2026 ────────
# gemini-1.5-flash and gemini-1.5-flash-8b have been retired — removed.
_GEMINI_MODELS = [
    "gemini-flash-lite-latest",   # highest free-tier rate limit, always available
    "gemini-2.0-flash-lite",      # lite variant, separate quota bucket
    "gemini-2.0-flash",           # standard quota
    "gemini-2.5-flash",           # highest quality but lower free quota
]


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _extract_text(text: str) -> str:
    """Strip markdown code fences that models sometimes wrap JSON in."""
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:].strip()
    elif text.startswith("```"):
        text = text[3:].strip()
    if text.endswith("```"):
        text = text[:-3].strip()
    return text


# ─────────────────────────────────────────────────────────────────────────────
# Provider 1 — OpenRouter
# ─────────────────────────────────────────────────────────────────────────────

def call_openrouter(messages: list, model: str, temperature: float = 0.7) -> dict:
    """
    Try the requested model first, then cycle through _OPENROUTER_MODELS on
    429 (rate-limit) or 503 (unavailable).  Returns on first success.
    """
    if not config.OPENROUTER_API_KEY:
        return {"success": False, "error": "OPENROUTER_API_KEY not set in .env"}

    headers = {
        "Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
        "Content-Type":  "application/json",
        "HTTP-Referer":  "http://localhost:8501",
        "X-Title":       "AI Content Engine",
    }

    # Build candidate list: requested model first, then rotation (deduped)
    candidates = [model] + [m for m in _OPENROUTER_MODELS if m != model]

    last_error = "No models attempted"
    for candidate in candidates:
        payload = {"model": candidate, "messages": messages, "temperature": temperature}
        for attempt in range(1, 3):   # max 2 attempts per model
            try:
                log.info("OpenRouter: trying %s (attempt %d)", candidate, attempt)
                resp = requests.post(_CHAT_URL, json=payload, headers=headers, timeout=30)

                # Credit / auth errors — no point retrying any model
                if resp.status_code in (401, 402, 403):
                    err = f"OpenRouter auth/credit error {resp.status_code}: {resp.text[:200]}"
                    log.warning(err)
                    return {"success": False, "error": err, "credit_issue": resp.status_code in (402,)}

                # Rate-limited on this model — try next model immediately
                if resp.status_code == 429:
                    last_error = f"OpenRouter {candidate} 429 rate-limited"
                    log.warning("OpenRouter %s rate-limited, trying next model", candidate)
                    break   # break inner loop → next candidate

                # Transient server error — retry same model once
                if resp.status_code in (500, 502, 503, 504) and attempt == 1:
                    log.warning("OpenRouter %s %d, retrying…", candidate, resp.status_code)
                    time.sleep(_RETRY_WAIT)
                    continue

                if resp.status_code != 200:
                    last_error = f"OpenRouter {candidate} HTTP {resp.status_code}: {resp.text[:200]}"
                    log.warning(last_error)
                    break   # try next candidate

                res_json = resp.json()
                content = (res_json["choices"][0]["message"].get("content") or "").strip()
                log.info("OpenRouter success: %s", candidate)
                return {"success": True, "data": _extract_text(content), "model": candidate}

            except Exception as exc:
                last_error = f"OpenRouter {candidate} exception: {exc}"
                log.warning(last_error)
                break   # try next candidate

    return {"success": False, "error": f"All OpenRouter models failed. Last: {last_error}"}


# ─────────────────────────────────────────────────────────────────────────────
# Provider 2 — Native Gemini (direct REST, no SDK)
# ─────────────────────────────────────────────────────────────────────────────

def call_free_gemini_fallback(messages: list, temperature: float = 0.7) -> dict:
    """
    Calls Gemini REST API directly using GEMINI_API_KEY.
    Cycles through _GEMINI_MODELS, skipping immediately on 429 or 404.
    Only models confirmed present in ListModels as of July 2026 are included.
    """
    gemini_key = os.getenv("GEMINI_API_KEY") or getattr(config, "GEMINI_API_KEY", "")
    if not gemini_key:
        return {"success": False, "error": "GEMINI_API_KEY not set in .env"}

    # Convert OpenAI-style messages to Gemini format
    # Merge consecutive system+user messages — Gemini only allows user/model roles
    gemini_contents = []
    for msg in messages:
        role = "user" if msg["role"] in ("user", "system") else "model"
        if gemini_contents and gemini_contents[-1]["role"] == role:
            # Merge into previous turn
            gemini_contents[-1]["parts"][0]["text"] += "\n" + msg["content"]
        else:
            gemini_contents.append({"role": role, "parts": [{"text": msg["content"]}]})

    body = {
        "contents": gemini_contents,
        "generationConfig": {"temperature": temperature, "maxOutputTokens": 1200},
    }
    headers = {"Content-Type": "application/json"}

    last_error = "No Gemini models attempted"
    for model_name in _GEMINI_MODELS:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_name}:generateContent?key={gemini_key}"
        )
        try:
            log.info("Gemini: trying %s…", model_name)
            resp = requests.post(url, json=body, headers=headers, timeout=25)

            if resp.ok:
                raw = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                log.info("Gemini success: %s", model_name)
                return {"success": True, "data": _extract_text(raw), "model": model_name}

            # Skip immediately — no retry — on quota or not-found errors
            if resp.status_code in (429, 404, 503):
                last_error = f"Gemini {model_name} {resp.status_code} — skipping"
                log.warning(last_error)
                continue

            last_error = f"Gemini {model_name} HTTP {resp.status_code}: {resp.text[:200]}"
            log.warning(last_error)
            continue

        except Exception as exc:
            last_error = f"Gemini {model_name} exception: {exc}"
            log.warning(last_error)
            continue

    return {"success": False, "error": last_error}


# ─────────────────────────────────────────────────────────────────────────────
# Provider 3 — Pollinations text (zero-key)
# ─────────────────────────────────────────────────────────────────────────────

def call_pollinations_text_fallback(messages: list) -> dict:
    """
    Zero-API-key fallback using Pollinations text AI.
    Tries POST first (structured), then GET (simple prompt) as inner fallback.
    502s are retried once with exponential backoff.
    """
    system_parts = [m["content"] for m in messages if m["role"] == "system"]
    user_parts   = [m["content"] for m in messages if m["role"] == "user"]

    # ── Attempt 1: POST with structured messages ──────────────────────────────
    for attempt in range(1, 3):
        try:
            log.info("Pollinations POST fallback (attempt %d)…", attempt)
            resp = requests.post(
                "https://text.pollinations.ai/",
                json={"messages": messages, "model": "openai", "seed": attempt * 7},
                timeout=45,
            )
            if resp.ok and resp.text.strip():
                log.info("Pollinations POST succeeded")
                return {"success": True, "data": _extract_text(resp.text.strip())}
            if resp.status_code in (502, 503, 504) and attempt == 1:
                log.warning("Pollinations POST %d, retrying…", resp.status_code)
                time.sleep(3)
                continue
            log.warning("Pollinations POST HTTP %d", resp.status_code)
            break
        except Exception as exc:
            log.warning("Pollinations POST exception: %s", exc)
            break

    # ── Attempt 2: GET with URL-encoded prompt ────────────────────────────────
    import urllib.parse
    combined = "\n\n".join(system_parts + user_parts)
    # Truncate to avoid URL length limits
    combined = combined[:2000]
    try:
        log.info("Pollinations GET fallback…")
        encoded = urllib.parse.quote(combined, safe="")
        resp = requests.get(
            f"https://text.pollinations.ai/{encoded}",
            timeout=45,
        )
        if resp.ok and resp.text.strip():
            log.info("Pollinations GET succeeded")
            return {"success": True, "data": _extract_text(resp.text.strip())}
        return {"success": False, "error": f"Pollinations GET HTTP {resp.status_code}"}
    except Exception as exc:
        return {"success": False, "error": f"Pollinations GET exception: {exc}"}
