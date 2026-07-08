"""text_gen.py — Text asset generation via OpenRouter / Gemini fallback.

Returns a dict with EXACTLY these keys (all downstream modules depend on this):
  {
    "tagline":     str,
    "blog_draft":  str,          # long-form blog intro
    "social_posts": {
        "post_1": str,           # Twitter  (≤280 chars)
        "post_2": str,           # Instagram
        "post_3": str,           # LinkedIn
    },
    "product":   str,            # extracted for critique / adapt callers
    "audience":  str,
    "tone":      str,
  }
"""

import json
import logging
import re

import config
from openrouter_client import call_openrouter, call_free_gemini_fallback, call_pollinations_text_fallback, _extract_text

logger = logging.getLogger("ai_content_engine")


# ─────────────────────────────────────────────────────────────────────────────
# Extraction helpers
# ─────────────────────────────────────────────────────────────────────────────

def _extract_product_audience_tone(prompt: str, tone: str = "Modern") -> tuple[str, str, str]:
    """
    Best-effort extraction of product, audience, and tone from a free-text prompt.
    Falls back gracefully so the pipeline never blocks.
    """
    product  = prompt.strip()[:120]   # first 120 chars as product description
    audience = "general consumers"    # safe default
    return product, audience, tone


def _normalize_social(raw_social) -> dict:
    """
    Convert ANY social format the LLM might return into the canonical
    {"post_1": str, "post_2": str, "post_3": str} dict.

    Handles:
      - Already-correct dict
      - Dict with twitter/instagram/linkedin keys
      - List of strings
      - Raw string with Post N: markers
    """
    if isinstance(raw_social, dict):
        # Handle post_1/post_2/post_3 keys
        if "post_1" in raw_social:
            posts = [
                str(raw_social.get("post_1", "")),
                str(raw_social.get("post_2", "")),
                str(raw_social.get("post_3", "")),
            ]
        # Handle twitter/instagram/linkedin keys
        elif "twitter" in raw_social or "instagram" in raw_social or "linkedin" in raw_social:
            posts = [
                str(raw_social.get("twitter", raw_social.get("post_1", ""))),
                str(raw_social.get("instagram", raw_social.get("post_2", ""))),
                str(raw_social.get("linkedin", raw_social.get("post_3", ""))),
            ]
        else:
            # Numbered keys: "1", "2", "3"
            posts = [str(raw_social.get(str(i), "")) for i in range(1, 4)]
    elif isinstance(raw_social, list):
        posts = [str(p) for p in raw_social[:3]]
    elif isinstance(raw_social, str):
        # Parse "Post 1: ...\nPost 2: ..." style
        found = re.findall(
            r"(?:Post\s*\d+\s*[:\-]|^\d+[.)]\s*)(.+?)(?=(?:Post\s*\d+|\d+[.)]|$))",
            raw_social, re.DOTALL | re.IGNORECASE | re.MULTILINE,
        )
        posts = [p.strip() for p in found[:3]] if found else [raw_social, "", ""]
    else:
        posts = ["", "", ""]

    # Pad to 3 entries
    while len(posts) < 3:
        posts.append("")

    return {"post_1": posts[0].strip(), "post_2": posts[1].strip(), "post_3": posts[2].strip()}


def _parse_llm_response(raw: str, prompt: str, tone: str) -> dict:
    """
    Parse the LLM JSON response into our canonical asset dict.
    Multi-strategy approach — never raises, always returns something usable.
    """
    product, audience, _ = _extract_product_audience_tone(prompt, tone)

    # Strategy 1: direct JSON parse
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = None

    # Strategy 2: extract JSON block from prose/markdown
    if data is None:
        m = re.search(r"\{[\s\S]*\}", raw)
        if m:
            try:
                data = json.loads(m.group())
            except json.JSONDecodeError:
                data = None

    if data and isinstance(data, dict):
        # Support both "blog" and "blog_draft" key names from the LLM
        blog_text = (
            data.get("blog_draft")
            or data.get("blog")
            or data.get("blog_intro")
            or prompt
        )
        raw_social = (
            data.get("social_posts")
            or data.get("social")
            or data.get("posts")
            or []
        )
        return {
            "tagline":     str(data.get("tagline", prompt)).strip(),
            "blog_draft":  str(blog_text).strip(),
            "social_posts": _normalize_social(raw_social),
            "product":     product,
            "audience":    audience,
            "tone":        tone,
        }

    # Strategy 3: plain-text fallback — use prompt as tagline, raw as blog
    logger.warning("text_gen: Could not parse JSON; using raw text fallback.")
    return {
        "tagline":     prompt[:100],
        "blog_draft":  raw,
        "social_posts": {"post_1": raw[:280], "post_2": "", "post_3": ""},
        "product":     product,
        "audience":    audience,
        "tone":        tone,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def generate_text_assets(prompt: str, tone: str = "Modern") -> dict:
    """
    Generate tagline, blog intro, and social posts for the given prompt.

    Returns the canonical asset dict on success.
    Returns an error dict  {"_error": str, ...defaults...} instead of raising —
    app.py checks for "_error" key and shows a user-friendly retry message.

    Provider chain (first success wins):
      1. OpenRouter  — rotates through 6 free models on 429
      2. Gemini      — rotates through 4 valid models, skips 429/404 immediately
      3. Pollinations — zero-key, POST then GET fallback
    """
    system_prompt = (
        "You are an expert marketing copywriter. "
        "Respond ONLY with a valid JSON object containing EXACTLY these keys:\n"
        '  "tagline"     : a single punchy tagline string\n'
        '  "blog_draft"  : a 200-300 word blog introduction string\n'
        '  "social_posts": an object with keys "post_1" (Twitter ≤280 chars), '
        '"post_2" (Instagram), "post_3" (LinkedIn)\n'
        "No markdown fences, no extra keys, no commentary. Pure JSON only."
    )
    user_message = (
        f"Create a complete marketing campaign for the following product/brief:\n\n"
        f"{prompt}\n\n"
        f"Brand tone: {tone}"
    )
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user",   "content": user_message},
    ]

    model = getattr(config, "TEXT_MODEL", None) or config.OPENROUTER_FREE_MODELS[0]

    # ── Provider 1: OpenRouter (rotates models on 429) ────────────────────────
    logger.info("text_gen: trying OpenRouter…")
    or_result = call_openrouter(messages, model, temperature=0.7)
    if or_result["success"]:
        logger.info("text_gen: OpenRouter succeeded (model=%s)", or_result.get("model"))
        return _parse_llm_response(or_result["data"], prompt, tone)

    logger.warning("text_gen: OpenRouter failed — %s", or_result.get("error"))

    # ── Provider 2: Gemini (rotates valid models, skips retired ones) ─────────
    logger.info("text_gen: trying Gemini fallback…")
    gemini_result = call_free_gemini_fallback(messages, temperature=0.7)
    if gemini_result["success"]:
        logger.info("text_gen: Gemini succeeded (model=%s)", gemini_result.get("model"))
        return _parse_llm_response(gemini_result["data"], prompt, tone)

    logger.warning("text_gen: Gemini failed — %s", gemini_result.get("error"))

    # ── Provider 3: Pollinations (zero-key, POST + GET) ───────────────────────
    logger.info("text_gen: trying Pollinations fallback…")
    poll_result = call_pollinations_text_fallback(messages)
    if poll_result["success"]:
        logger.info("text_gen: Pollinations succeeded")
        return _parse_llm_response(poll_result["data"], prompt, tone)

    logger.warning("text_gen: Pollinations failed — %s", poll_result.get("error"))

    # ── All providers failed — return error dict, do NOT raise ────────────────
    error_summary = (
        f"All text generation providers are temporarily unavailable.\n"
        f"  OpenRouter:   {or_result.get('error', 'n/a')}\n"
        f"  Gemini:       {gemini_result.get('error', 'n/a')}\n"
        f"  Pollinations: {poll_result.get('error', 'n/a')}"
    )
    logger.error("text_gen: %s", error_summary)

    # Return a structured error dict — app.py checks for '_error' key
    product, audience, _ = _extract_product_audience_tone(prompt, tone)
    return {
        "_error":      error_summary,
        "tagline":     "",
        "blog_draft":  "",
        "social_posts": {"post_1": "", "post_2": "", "post_3": ""},
        "product":     product,
        "audience":    audience,
        "tone":        tone,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Motion prompt builder
# ─────────────────────────────────────────────────────────────────────────────

def build_motion_prompt(product: str, tagline: str, tone: str, audience: str = "") -> str:
    """
    Build a packed motion prompt for generate_video().
    Format: "product|||tagline|||tone|||audience"
    generate_video() splits on '|||' to drive overlay colours, grading, and scene style.
    """
    import re as _re
    clean = product.split(".")[0].split(",")[0]
    clean = _re.sub(r'(?i)target\s+audience.*', '', clean).strip()
    return f"{clean}|||{tagline}|||{tone}|||{audience}"
