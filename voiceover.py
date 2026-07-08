"""voiceover.py — Voiceover Generation for Content Engine Pro.

Two-stage pipeline:
  Stage 1 — Script adapter (Gemini → Pollinations → local rule-based)
      Rewrites the blog intro into a short voiceover script.

  Stage 2 — Audio synthesis (first success wins)
      1. pyttsx3  — 100% offline, uses Windows SAPI voices, no internet needed
      2. gTTS     — Google TTS library (requires internet)
      3. Google Translate TTS endpoint — 200-char last resort

Public API:
  generate_voiceover(blog_text: str) -> dict
    Success: {"success": True,  "script": str, "audio_path": str, "provider": str}
    Failure: {"success": False, "script": str, "error": str}
"""

import io
import logging
import re
import tempfile
import time
from pathlib import Path

import requests
import config

logger = logging.getLogger("ai_content_engine")


# ─────────────────────────────────────────────────────────────────────────────
# Stage 1 — Script adapter
# ─────────────────────────────────────────────────────────────────────────────

_SCRIPT_SYSTEM = (
    "Rewrite this blog intro as a voiceover script. "
    "Add commas for breath pauses, ellipses for dramatic pauses. "
    "Short sentences (max 15 words each). "
    "Remove visual references. Output plain text only — no bullet points, no headers."
)


def _adapt_to_script(blog_text: str) -> dict:
    """Rewrite blog text into a voiceover script. Never raises."""
    if not blog_text or not blog_text.strip():
        return {"success": True, "data": blog_text}

    messages = [
        {"role": "system", "content": _SCRIPT_SYSTEM},
        {"role": "user",   "content": blog_text.strip()},
    ]

    # ── Gemini — try multiple models, skip immediately on 429 ─────────────────
    if config.GEMINI_API_KEY:
        gemini_models = [
            "gemini-2.0-flash",
            "gemini-1.5-flash",
            "gemini-1.5-flash-8b",
        ]
        for model_name in gemini_models:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent?key={config.GEMINI_API_KEY}"
            )
            payload = {
                "system_instruction": {"parts": [{"text": _SCRIPT_SYSTEM}]},
                "contents": [{"parts": [{"text": blog_text.strip()}]}],
                "generationConfig": {"temperature": 0.5, "maxOutputTokens": 600},
            }
            try:
                resp = requests.post(url, json=payload, timeout=15)  # short timeout
                if resp.status_code == 200:
                    text = resp.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                    logger.info("Script adapter: Gemini %s succeeded.", model_name)
                    return {"success": True, "data": text}
                elif resp.status_code == 429:
                    logger.warning("Script adapter: Gemini %s rate-limited, trying next.", model_name)
                    continue  # immediately try next model, no sleep
                else:
                    logger.warning("Script adapter Gemini %s HTTP %s", model_name, resp.status_code)
                    continue
            except Exception as exc:
                logger.warning("Script adapter Gemini %s: %s", model_name, exc)
                continue

    # ── Pollinations (always free, no key) ────────────────────────────────────
    try:
        resp = requests.post(
            "https://text.pollinations.ai/",
            json={"messages": messages, "model": "openai", "seed": 7},
            timeout=20,  # reduced from 45
        )
        if resp.status_code == 200 and resp.text.strip():
            logger.info("Script adapter: Pollinations succeeded.")
            return {"success": True, "data": resp.text.strip()}
    except Exception as exc:
        logger.warning("Script adapter Pollinations: %s", exc)

    # ── Local basic adapter (always works, no network) ────────────────────────
    logger.warning("Script adapter: all LLMs failed — using local rule-based adapter.")
    return {"success": True, "data": _basic_adapter(blog_text)}


def _basic_adapter(text: str) -> str:
    """Split long sentences into ≤15-word chunks with comma pauses."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    out: list[str] = []
    for sentence in sentences:
        words = sentence.split()
        while len(words) > 15:
            out.append(" ".join(words[:15]) + ",")
            words = words[15:]
        if words:
            out.append(" ".join(words))
    return " ".join(out)


# ─────────────────────────────────────────────────────────────────────────────
# Stage 2 — Audio synthesis
# ─────────────────────────────────────────────────────────────────────────────

def _save_audio(data: bytes, suffix: str = "mp3") -> str:
    path = Path("generated") / f"voiceover_{int(time.time())}.{suffix}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return str(path)


# ── Provider 1: pyttsx3 — 100% offline, Windows SAPI ─────────────────────────

def _tts_pyttsx3(script: str) -> dict:
    """
    Uses Windows built-in SAPI voices via pyttsx3.
    Completely offline — no internet required.
    NOTE: Windows SAPI saves WAV format regardless of file extension.
    """
    try:
        import pyttsx3
        logger.info("Voiceover: trying pyttsx3 (offline)…")

        engine = pyttsx3.init()

        # Prefer Zira (female) for a warmer marketing voiceover feel
        voices = engine.getProperty("voices")
        for voice in voices:
            if "zira" in voice.name.lower():
                engine.setProperty("voice", voice.id)
                break

        engine.setProperty("rate", 165)
        engine.setProperty("volume", 1.0)

        # Save as .wav — Windows SAPI always produces WAV (RIFF) bytes
        tmp = tempfile.mktemp(suffix=".wav")
        engine.save_to_file(script, tmp)
        engine.runAndWait()

        tmp_path = Path(tmp)
        if tmp_path.exists() and tmp_path.stat().st_size > 512:
            data = tmp_path.read_bytes()
            tmp_path.unlink(missing_ok=True)
            path = _save_audio(data, "wav")   # save as .wav so st.audio() decodes it correctly
            return {"success": True, "audio_path": path, "provider": "pyttsx3 (offline Windows SAPI)"}

        tmp_path.unlink(missing_ok=True)
        return {"success": False, "error": "pyttsx3 produced empty audio file."}

    except ImportError:
        return {"success": False, "error": "pyttsx3 not installed — run: pip install pyttsx3"}
    except Exception as exc:
        logger.warning("pyttsx3 failed: %s", exc)
        return {"success": False, "error": str(exc)}


# ── Provider 2: gTTS — requires internet ──────────────────────────────────────

def _tts_gtts(script: str) -> dict:
    """
    gTTS — Google Text-to-Speech Python library.
    Free, no API key, natural voice, but requires internet access.
    pip install gTTS
    """
    try:
        from gtts import gTTS
        logger.info("Voiceover: trying gTTS…")
        buf = io.BytesIO()
        gTTS(text=script, lang="en", slow=False).write_to_fp(buf)
        data = buf.getvalue()
        if len(data) > 512:
            path = _save_audio(data, "mp3")
            return {"success": True, "audio_path": path, "provider": "gTTS"}
        return {"success": False, "error": "gTTS returned empty audio."}
    except ImportError:
        return {"success": False, "error": "gTTS not installed — run: pip install gTTS"}
    except Exception as exc:
        logger.warning("gTTS failed: %s", exc)
        return {"success": False, "error": str(exc)}


# ── Provider 3: Google Translate TTS endpoint — 200-char fallback ─────────────

def _tts_google_translate(script: str) -> dict:
    """Unofficial Google Translate TTS. No key. Hard 200-char limit."""
    text = script[:200]
    url = (
        "https://translate.google.com/translate_tts"
        f"?ie=UTF-8&q={requests.utils.quote(text)}&tl=en&client=tw-ob"
    )
    try:
        logger.info("Voiceover: trying Google Translate TTS (200-char fallback)…")
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        if resp.status_code == 200 and resp.content:
            path = _save_audio(resp.content, "mp3")
            return {"success": True, "audio_path": path, "provider": "Google Translate TTS (truncated)"}
        return {"success": False, "error": f"Google Translate TTS HTTP {resp.status_code}"}
    except Exception as exc:
        logger.warning("Google Translate TTS failed: %s", exc)
        return {"success": False, "error": str(exc)}


# ─────────────────────────────────────────────────────────────────────────────
# Public entry point
# ─────────────────────────────────────────────────────────────────────────────

def generate_voiceover(blog_text: str) -> dict:
    """
    Two-stage pipeline: adapt blog → synthesise audio.

    Returns:
        Success: {"success": True,  "script": str, "audio_path": str, "provider": str}
        Failure: {"success": False, "script": str, "error": str}
    """
    # Stage 1 — adapt to voiceover script
    adapt_result = _adapt_to_script(blog_text)
    script = adapt_result.get("data", blog_text)

    # Stage 2 — try providers in order, first success wins
    for provider_fn in (_tts_pyttsx3, _tts_gtts, _tts_google_translate):
        result = provider_fn(script)
        if result["success"]:
            logger.info("Voiceover: audio generated via %s", result["provider"])
            return {
                "success":    True,
                "script":     script,
                "audio_path": result["audio_path"],
                "provider":   result["provider"],
            }
        logger.warning("Voiceover provider failed: %s", result["error"])

    return {
        "success": False,
        "script":  script,
        "error":   "All TTS providers failed.",
    }
