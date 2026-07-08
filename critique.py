"""critique.py — Self-Critique Loop for Content Engine Pro.

Flow:
  1. LLM critic evaluates tagline, blog, and social posts against the user brief.
  2. Any asset that fails gets the critic's specific feedback injected and
     regenerated from scratch (same provider chain as text_gen.py).
  3. Maximum 2 retry attempts per asset. On persistent failure a warning dict
     is returned so the UI can surface a visible flag to the user.

Public API:
  run_critique_loop(tagline, blog, social, product, audience, tone)
    → {
        "tagline":  str,
        "blog":     str,
        "social":   {"post_1": str, "post_2": str, "post_3": str},
        "warnings": [{"asset": str, "issue": str}]   # empty on full success
      }
"""
# ── BEGIN: SELF-CRITIQUE LOOP ─────────────────────────────────────────────────

import json
import logging
import re
import requests

import config

logger = logging.getLogger("ai_content_engine")

MAX_RETRIES = 2   # per spec: fail after 2 retries, surface warning to user


# ─────────────────────────────────────────────────────────────────────────────
# Critic prompt (exactly as specified in the brief)
# ─────────────────────────────────────────────────────────────────────────────

_CRITIC_SYSTEM = (
    "You are a senior content strategist reviewing campaign copy. "
    'Grade each asset: { "tagline": { "pass": bool, "issue": string|null }, '
    '"blog": { "pass": bool, "issue": string|null }, '
    '"social": { "pass": bool, "issue": string|null } } '
    "Fail if: tone mismatch, audience ignored, length exceeded, or product description contradicted. "
    "Return ONLY valid JSON — no markdown fences, no extra commentary."
)

_CRITIC_USER = """Campaign brief:
- Product: {product}
- Target Audience: {audience}
- Brand Tone: {tone}

Assets to review:

TAGLINE:
{tagline}

BLOG INTRO:
{blog}

SOCIAL POSTS:
{social_text}

Respond with JSON only."""


# ─────────────────────────────────────────────────────────────────────────────
# Regeneration prompts (inject critic feedback to guide the rewrite)
# ─────────────────────────────────────────────────────────────────────────────

_REGEN_TAGLINE = """You are an expert copywriter. Rewrite the campaign tagline.

Product: {product}
Target Audience: {audience}
Brand Tone: {tone}

Previous tagline that FAILED quality review:
  "{previous}"

Critic feedback: {issue}

Write a single, punchy, memorable tagline only. No extra commentary."""

_REGEN_BLOG = """You are an expert copywriter. Rewrite the blog introduction.

Product: {product}
Target Audience: {audience}
Brand Tone: {tone}
Campaign Tagline: {tagline}

Previous blog intro that FAILED quality review:
  {previous}

Critic feedback: {issue}

Write a 200-300 word blog introduction only. No extra commentary."""

_REGEN_SOCIAL = """You are an expert copywriter. Rewrite the social posts.

Product: {product}
Target Audience: {audience}
Brand Tone: {tone}
Campaign Tagline: {tagline}

Previous social posts that FAILED quality review:
  {previous}

Critic feedback: {issue}

Output exactly in this format:
- Post 1: (Twitter post, max 280 chars, with hashtags)
- Post 2: (Instagram post, engaging, with hashtags)
- Post 3: (LinkedIn post, professional tone, with hashtags)

No extra commentary."""


# ─────────────────────────────────────────────────────────────────────────────
# LLM helper — reuses the same provider chain as text_gen.py
# ─────────────────────────────────────────────────────────────────────────────

def _llm_call(prompt: str, system: str | None = None) -> dict:
    """
    Single LLM call through the OpenRouter → Gemini → Pollinations chain.
    Returns {"success": True, "data": str} or {"success": False, "error": str}.
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    # ── OpenRouter (free models, preferred) ──────────────────────────────────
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
                          "temperature": 0.3, "max_tokens": 800},
                    headers=headers, timeout=45,
                )
                if resp.status_code == 200:
                    text = resp.json()["choices"][0]["message"]["content"].strip()
                    logger.info("Critique LLM: OpenRouter/%s succeeded.", model)
                    return {"success": True, "data": text}
                logger.warning("Critique OpenRouter %s HTTP %s", model, resp.status_code)
            except Exception as exc:
                logger.warning("Critique OpenRouter %s: %s", model, exc)

    # ── Gemini fallback ───────────────────────────────────────────────────────
    if config.GEMINI_API_KEY:
        url = f"{config.GEMINI_API_URL}?key={config.GEMINI_API_KEY}"
        payload: dict = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 800},
        }
        if system:
            payload["system_instruction"] = {"parts": [{"text": system}]}
        try:
            resp = requests.post(url, json=payload, timeout=45)
            if resp.status_code == 200:
                text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                logger.info("Critique LLM: Gemini succeeded.")
                return {"success": True, "data": text}
            logger.warning("Critique Gemini HTTP %s", resp.status_code)
        except Exception as exc:
            logger.warning("Critique Gemini: %s", exc)

    # ── Pollinations last resort ──────────────────────────────────────────────
    try:
        resp = requests.post(
            "https://text.pollinations.ai/",
            json={"messages": messages, "model": "openai", "seed": 99},
            timeout=45,
        )
        if resp.status_code == 200 and resp.text.strip():
            return {"success": True, "data": resp.text.strip()}
    except Exception as exc:
        logger.warning("Critique Pollinations: %s", exc)

    return {"success": False, "error": "All LLM providers failed during critique."}


# ─────────────────────────────────────────────────────────────────────────────
# Critic — grade all three assets in one LLM call
# ─────────────────────────────────────────────────────────────────────────────

def _grade(tagline: str, blog: str, social: dict,
           product: str, audience: str, tone: str) -> dict:
    """
    Call the LLM critic and parse its JSON response.
    Returns the parsed dict, or a "pass everything" fallback on parse failure.
    """
    social_text = (
        f"Post 1 (Twitter):    {social.get('post_1','')}\n"
        f"Post 2 (Instagram):  {social.get('post_2','')}\n"
        f"Post 3 (LinkedIn):   {social.get('post_3','')}"
    )
    prompt = _CRITIC_USER.format(
        product=product, audience=audience, tone=tone,
        tagline=tagline, blog=blog, social_text=social_text,
    )

    result = _llm_call(prompt, system=_CRITIC_SYSTEM)
    if not result["success"]:
        logger.warning("Critic LLM failed — skipping critique: %s", result["error"])
        return _pass_all()

    raw = result["data"]

    # Strip markdown code fences if the model wrapped the JSON anyway
    raw = re.sub(r"```(?:json)?", "", raw).strip().strip("`").strip()

    try:
        grades = json.loads(raw)
        # Validate structure; fill missing keys with pass
        for key in ("tagline", "blog", "social"):
            if key not in grades or not isinstance(grades[key], dict):
                grades[key] = {"pass": True, "issue": None}
            grades[key].setdefault("pass", True)
            grades[key].setdefault("issue", None)
        return grades
    except json.JSONDecodeError:
        logger.warning("Critic returned non-JSON: %s", raw[:300])
        return _pass_all()


def _pass_all() -> dict:
    return {
        "tagline": {"pass": True, "issue": None},
        "blog":    {"pass": True, "issue": None},
        "social":  {"pass": True, "issue": None},
    }


# ─────────────────────────────────────────────────────────────────────────────
# Per-asset regenerators
# ─────────────────────────────────────────────────────────────────────────────

def _regen_tagline(previous: str, issue: str,
                   product: str, audience: str, tone: str) -> str | None:
    prompt = _REGEN_TAGLINE.format(
        product=product, audience=audience, tone=tone,
        previous=previous, issue=issue,
    )
    r = _llm_call(prompt)
    if r["success"]:
        # Strip any surrounding quotes or asterisks from a bare tagline
        return r["data"].strip().strip('"').strip("'").strip("*").splitlines()[0].strip()
    return None


def _regen_blog(previous: str, issue: str, tagline: str,
                product: str, audience: str, tone: str) -> str | None:
    prompt = _REGEN_BLOG.format(
        product=product, audience=audience, tone=tone,
        tagline=tagline, previous=previous, issue=issue,
    )
    r = _llm_call(prompt)
    return r["data"] if r["success"] else None


def _regen_social(previous: dict, issue: str, tagline: str,
                  product: str, audience: str, tone: str) -> dict | None:
    """Regenerate social posts and return a {"post_1", "post_2", "post_3"} dict."""
    prev_text = (
        f"Post 1: {previous.get('post_1','')}\n"
        f"Post 2: {previous.get('post_2','')}\n"
        f"Post 3: {previous.get('post_3','')}"
    )
    prompt = _REGEN_SOCIAL.format(
        product=product, audience=audience, tone=tone,
        tagline=tagline, previous=prev_text, issue=issue,
    )
    r = _llm_call(prompt)
    if not r["success"]:
        return None

    raw = r["data"]
    # Re-use the same multi-strategy parser as text_gen._parse_response
    posts: list[str] = []

    # Strategy A: "- Post N: ..."
    posts = [
        p.strip()
        for p in re.findall(
            r"-\s*Post\s*\d+\s*:\s*(.+?)(?=\n\s*-\s*Post\s*\d+\s*:|\Z)",
            raw, re.DOTALL | re.IGNORECASE,
        )
    ]
    # Strategy B: numbered list
    if not posts:
        posts = [
            p.strip()
            for p in re.findall(
                r"(?:^|\n)\s*\**\d+\**[.)]\s*(.+?)(?=\n\s*\**\d+\**[.)]|\Z)",
                raw, re.DOTALL,
            )
        ]
    # Strategy C: blank-line split
    if not posts and raw.strip():
        posts = [c.strip() for c in re.split(r"\n{2,}", raw) if c.strip()][:3]

    posts = [p.strip() for p in posts[:3]]
    while len(posts) < 3:
        posts.append("")

    return {"post_1": posts[0], "post_2": posts[1], "post_3": posts[2]}


# ─────────────────────────────────────────────────────────────────────────────
# Public entry point
# ─────────────────────────────────────────────────────────────────────────────

def run_critique_loop(
    tagline: str,
    blog: str,
    social: dict,
    product: str,
    audience: str,
    tone: str,
) -> dict:
    """
    Run the self-critique loop.

    Grades all three assets; retries any failing asset up to MAX_RETRIES times.
    Persistent failures are collected as warnings instead of raising exceptions.

    Returns:
        {
            "tagline":  str,
            "blog":     str,
            "social":   {"post_1": str, "post_2": str, "post_3": str},
            "warnings": [{"asset": str, "issue": str}]
        }
    """
    warnings: list[dict] = []
    current_tagline = tagline
    current_blog    = blog
    current_social  = dict(social)  # shallow copy — safe for str values

    logger.info("Critique loop starting (max %d retries per asset)…", MAX_RETRIES)

    for attempt in range(1, MAX_RETRIES + 2):   # attempts 1, 2, 3 → retry 1, retry 2, warn
        grades = _grade(
            current_tagline, current_blog, current_social,
            product, audience, tone,
        )

        needs_retry = False

        # ── Tagline ──────────────────────────────────────────────────────────
        if not grades["tagline"]["pass"]:
            issue = grades["tagline"]["issue"] or "Quality check failed."
            if attempt <= MAX_RETRIES:
                logger.info("Critique: tagline failed (attempt %d) — %s", attempt, issue)
                new_tl = _regen_tagline(current_tagline, issue, product, audience, tone)
                if new_tl:
                    current_tagline = new_tl
                needs_retry = True
            else:
                logger.warning("Critique: tagline STILL failing after %d retries — surfacing warning.", MAX_RETRIES)
                warnings.append({"asset": "tagline", "issue": issue})

        # ── Blog ─────────────────────────────────────────────────────────────
        if not grades["blog"]["pass"]:
            issue = grades["blog"]["issue"] or "Quality check failed."
            if attempt <= MAX_RETRIES:
                logger.info("Critique: blog failed (attempt %d) — %s", attempt, issue)
                new_blog = _regen_blog(current_blog, issue, current_tagline, product, audience, tone)
                if new_blog:
                    current_blog = new_blog
                needs_retry = True
            else:
                logger.warning("Critique: blog STILL failing after %d retries — surfacing warning.", MAX_RETRIES)
                warnings.append({"asset": "blog", "issue": issue})

        # ── Social ───────────────────────────────────────────────────────────
        if not grades["social"]["pass"]:
            issue = grades["social"]["issue"] or "Quality check failed."
            if attempt <= MAX_RETRIES:
                logger.info("Critique: social failed (attempt %d) — %s", attempt, issue)
                new_social = _regen_social(current_social, issue, current_tagline, product, audience, tone)
                if new_social:
                    current_social = new_social
                needs_retry = True
            else:
                logger.warning("Critique: social STILL failing after %d retries — surfacing warning.", MAX_RETRIES)
                warnings.append({"asset": "social", "issue": issue})

        # All assets passed — we're done early
        if not needs_retry:
            logger.info("Critique loop: all assets passed on attempt %d.", attempt)
            break

    return {
        "tagline":  current_tagline,
        "blog":     current_blog,
        "social":   current_social,
        "warnings": warnings,
    }

# ── END: SELF-CRITIQUE LOOP ───────────────────────────────────────────────────
