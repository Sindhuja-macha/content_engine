"""adapt.py — Multi-Channel Adaptation for Content Engine Pro.

Rewrites tagline, blog, and social posts for a target channel without
re-running the expensive image and video pipelines.

Supported channels (per spec):
  - "B2B LinkedIn"
  - "Gen-Z TikTok"
  - "Parents Facebook"

Public API:
  adapt_for_channel(tagline, blog, social, channel) -> dict
    Success: {"success": True, "tagline": str, "blog": str,
              "social": {"post_1": str, "post_2": str, "post_3": str},
              "channel": str}
    Failure: {"success": False, "error": str, "channel": str}
"""
# ── BEGIN: MULTI-CHANNEL ADAPTATION ──────────────────────────────────────────

import json
import logging
import re
import requests

import config

logger = logging.getLogger("ai_content_engine")

# Channels exposed in the UI dropdown (order matters for Streamlit selectbox)
SUPPORTED_CHANNELS = ["B2B LinkedIn", "Gen-Z TikTok", "Parents Facebook"]


# ─────────────────────────────────────────────────────────────────────────────
# Adaptation prompt (exactly as specified in the brief)
# ─────────────────────────────────────────────────────────────────────────────

_ADAPT_SYSTEM = (
    "You are an expert marketing copywriter specialising in platform-native tone. "
    "Return ONLY valid JSON — no markdown fences, no extra commentary."
)

_ADAPT_USER = """Rewrite these three assets for {channel}:
1. Tagline: {tagline}
2. Blog: {blog}
3. Social: {social_json}

Adapt tone, vocabulary, emoji for the target channel.

Return JSON with EXACTLY these three keys (no others):
{{
  "tagline": "<rewritten tagline>",
  "blog":    "<rewritten blog intro>",
  "social":  {{
    "post_1": "<platform-native Twitter/X post>",
    "post_2": "<platform-native Instagram post>",
    "post_3": "<platform-native LinkedIn/TikTok/Facebook post>"
  }}
}}"""


# ─────────────────────────────────────────────────────────────────────────────
# LLM call helper (same provider chain)
# ─────────────────────────────────────────────────────────────────────────────

def _llm_call(prompt: str, system: str) -> dict:
    """OpenRouter → Gemini → Pollinations."""
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]

    # ── OpenRouter ────────────────────────────────────────────────────────────
    if config.OPENROUTER_API_KEY:
        headers = {
            "Authorization": f"Bearer {config.OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://ai-content-engine.local",
            "X-Title": "AI Content Engine Pro",
        }
        for model in config.OPENROUTER_FREE_MODELS:
            try:
                resp = requests.post(
                    f"{config.OPENROUTER_BASE_URL}/chat/completions",
                    json={"model": model, "messages": messages,
                          "temperature": 0.7, "max_tokens": 1200},
                    headers=headers, timeout=45,
                )
                if resp.status_code == 200:
                    text = resp.json()["choices"][0]["message"]["content"].strip()
                    logger.info("Adapt LLM: OpenRouter/%s succeeded.", model)
                    return {"success": True, "data": text}
                logger.warning("Adapt OpenRouter %s HTTP %s", model, resp.status_code)
            except Exception as exc:
                logger.warning("Adapt OpenRouter %s: %s", model, exc)

    # ── Gemini ────────────────────────────────────────────────────────────────
    if config.GEMINI_API_KEY:
        url = f"{config.GEMINI_API_URL}?key={config.GEMINI_API_KEY}"
        payload = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1200},
        }
        try:
            resp = requests.post(url, json=payload, timeout=45)
            if resp.status_code == 200:
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                logger.info("Adapt LLM: Gemini succeeded.")
                return {"success": True, "data": text}
            logger.warning("Adapt Gemini HTTP %s", resp.status_code)
        except Exception as exc:
            logger.warning("Adapt Gemini: %s", exc)

    # ── Pollinations ──────────────────────────────────────────────────────────
    try:
        resp = requests.post(
            "https://text.pollinations.ai/",
            json={"messages": messages, "model": "openai", "seed": 42},
            timeout=45,
        )
        if resp.status_code == 200 and resp.text.strip():
            logger.info("Adapt LLM: Pollinations succeeded.")
            return {"success": True, "data": resp.text.strip()}
    except Exception as exc:
        logger.warning("Adapt Pollinations: %s", exc)

    return {"success": False, "error": "All LLM providers failed during channel adaptation."}


# ─────────────────────────────────────────────────────────────────────────────
# JSON extraction helper
# ─────────────────────────────────────────────────────────────────────────────

def _extract_json(raw: str) -> dict | None:
    """
    Try to extract the JSON object from the LLM response.
    Handles markdown code fences and leading/trailing prose.
    """
    # Strip ```json ... ``` fences
    cleaned = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()

    # Direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Try to find the outermost {...} block
    m = re.search(r"\{[\s\S]*\}", cleaned)
    if m:
        try:
            return json.loads(m.group())
        except json.JSONDecodeError:
            pass

    return None


# ─────────────────────────────────────────────────────────────────────────────
# Public entry point
# ─────────────────────────────────────────────────────────────────────────────

def adapt_for_channel(
    tagline: str,
    blog: str,
    social: dict,
    channel: str,
) -> dict:
    """
    Rewrite tagline, blog, and social posts for the given channel.
    Image and video assets are NOT touched.

    Args:
        tagline: Current tagline string.
        blog:    Current blog intro string.
        social:  Dict with keys post_1, post_2, post_3 (or twitter/instagram/linkedin).
        channel: One of SUPPORTED_CHANNELS.

    Returns:
        Success: {"success": True, "tagline": str, "blog": str,
                  "social": {"post_1": str, "post_2": str, "post_3": str},
                  "channel": str}
        Failure: {"success": False, "error": str, "channel": str}
    """
    # ── Input validation ──────────────────────────────────────────────────────
    if not tagline or not tagline.strip():
        return {"success": False, "error": "No tagline to adapt.", "channel": channel}
    if not blog or not blog.strip():
        return {"success": False, "error": "No blog text to adapt.", "channel": channel}
    if channel not in SUPPORTED_CHANNELS:
        return {
            "success": False,
            "error": f"Unknown channel '{channel}'. Must be one of: {SUPPORTED_CHANNELS}",
            "channel": channel,
        }

    # Normalise social keys (handle both post_1 and twitter key formats)
    normalised_social = {
        "post_1": social.get("post_1") or social.get("twitter", ""),
        "post_2": social.get("post_2") or social.get("instagram", ""),
        "post_3": social.get("post_3") or social.get("linkedin", ""),
    }

    # ── Build prompt ──────────────────────────────────────────────────────────
    social_json_str = json.dumps(normalised_social, ensure_ascii=False)
    prompt = _ADAPT_USER.format(
        channel=channel,
        tagline=tagline.strip(),
        blog=blog.strip(),
        social_json=social_json_str,
    )

    # ── LLM call ──────────────────────────────────────────────────────────────
    result = _llm_call(prompt, _ADAPT_SYSTEM)
    if not result["success"]:
        return {"success": False, "error": result["error"], "channel": channel}

    # ── Parse JSON response ───────────────────────────────────────────────────
    data = _extract_json(result["data"])
    if not data:
        logger.warning("Channel adaptation: could not parse JSON from LLM response: %s",
                       result["data"][:300])
        return {
            "success": False,
            "error":   "LLM returned malformed JSON. Try again.",
            "channel": channel,
        }

    # ── Extract fields with safe fallbacks ───────────────────────────────────
    adapted_tagline = str(data.get("tagline", tagline)).strip()
    adapted_blog    = str(data.get("blog", blog)).strip()

    # Social can be a nested dict or might be missing
    raw_social = data.get("social", {})
    if isinstance(raw_social, dict):
        adapted_social = {
            "post_1": str(raw_social.get("post_1", normalised_social["post_1"])).strip(),
            "post_2": str(raw_social.get("post_2", normalised_social["post_2"])).strip(),
            "post_3": str(raw_social.get("post_3", normalised_social["post_3"])).strip(),
        }
    else:
        # Unexpected type — keep originals
        adapted_social = normalised_social

    logger.info("Channel adaptation complete for '%s'.", channel)

    return {
        "success": True,
        "tagline": adapted_tagline,
        "blog":    adapted_blog,
        "social":  adapted_social,
        "channel": channel,
    }

# ── END: MULTI-CHANNEL ADAPTATION ────────────────────────────────────────────
