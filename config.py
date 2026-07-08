"""config.py — Environment variables and model constants."""
import os
from dotenv import load_dotenv

load_dotenv()

# ── API Keys ──────────────────────────────────────────────────────────────────
GEMINI_API_KEY: str  = os.getenv("GEMINI_API_KEY", "")   # Google AI Studio (free)
HF_API_KEY: str      = os.getenv("HF_API_KEY", "") or os.getenv("HF_TOKEN", "")  # optional
FAL_KEY: str         = os.getenv("FAL_KEY", "")           # optional, for MP4 video
OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")  # optional fallback

# ── Gemini model ──────────────────────────────────────────────────────────────
GEMINI_MODEL: str = "gemini-2.0-flash"
GEMINI_API_URL: str = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{GEMINI_MODEL}:generateContent"
)

# ── Pollinations (no key, always free) ───────────────────────────────────────
POLLINATIONS_TEXT_URL: str  = "https://text.pollinations.ai/{prompt}"
POLLINATIONS_IMAGE_URL: str = "https://image.pollinations.ai/prompt/{prompt}"

# ── HuggingFace image models (tried in order, requires HF_TOKEN) ─────────────
HF_IMAGE_MODELS: list[str] = [
    "black-forest-labs/FLUX.1-schnell",
    "black-forest-labs/FLUX.1-dev",
]
HF_INFERENCE_URL: str = "https://api-inference.huggingface.co/models/{model}"

# ── OpenRouter base URL ───────────────────────────────────────────────────────
OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
OPENROUTER_FREE_MODELS: list[str] = [
    "meta-llama/llama-3.3-70b-instruct:free",
    "meta-llama/llama-3.1-8b-instruct:free",
    "meta-llama/llama-3.2-3b-instruct:free",
    "mistralai/mistral-7b-instruct:free",
    "mistralai/mistral-nemo:free",
    "google/gemma-2-9b-it:free",
    "qwen/qwen-2-7b-instruct:free",
    "microsoft/phi-3-mini-128k-instruct:free",
]

# ── Tone → image style ────────────────────────────────────────────────────────
TONE_STYLE: dict[str, str] = {
    "Premium": "photorealistic luxury advertisement, hyper-detailed, 8K, studio lighting",
    "Eco":     "watercolor nature illustration, organic textures, soft greens and earth tones",
    "Playful": "3D cartoon render, vibrant saturated colors, playful bold composition",
    "Luxury":  "studio product photography, dark dramatic backdrop, golden rim lighting",
    "Minimal": "Apple-style product shot, pure white background, minimal shadows, ultra-clean",
    "Modern":  "modern editorial product photography, clean geometric composition",
}


# ═══════════════════════════════════════════════════════════════════════════════
# [ADDITION 1] Self-Critique Loop constants
# ═══════════════════════════════════════════════════════════════════════════════
CRITIQUE_MAX_RETRIES: int = 2        # max re-generations per failing asset
CRITIQUE_TEMPERATURE: float = 0.3   # lower = more deterministic grading

# ═══════════════════════════════════════════════════════════════════════════════
# [ADDITION 2] Voiceover Generation constants
# ═══════════════════════════════════════════════════════════════════════════════
VOICEOVER_MAX_WORDS_PER_SENTENCE: int = 15      # script adapter constraint
VOICEOVER_FAL_VOICE: str = "Charlotte"          # playai-tts voice
VOICEOVER_FAL_KOKORO_VOICE: str = "af_heart"    # kokoro voice
VOICEOVER_GTTS_MAX_CHARS: int = 200             # Google TTS hard limit
VOICEOVER_OUTPUT_DIR: str = "generated"         # where .mp3 files are saved

# ═══════════════════════════════════════════════════════════════════════════════
# [ADDITION 3] Multi-Channel Adaptation constants
# ═══════════════════════════════════════════════════════════════════════════════
ADAPT_CHANNELS: list[str] = ["B2B LinkedIn", "Gen-Z TikTok", "Parents Facebook"]
ADAPT_TEMPERATURE: float = 0.7     # higher = more creative channel-native rewrites


def validate_config() -> None:
    """
    Warn if no text-generation API is available.
    Gemini key is preferred; Pollinations works with no key at all.
    Never blocks the app — just logs what's available.
    """
    has_gemini     = bool(GEMINI_API_KEY)
    has_hf         = bool(HF_API_KEY)
    has_fal        = bool(FAL_KEY)
    has_openrouter = bool(OPENROUTER_API_KEY)

    lines = ["API Key Status:"]
    lines.append(f"  Gemini (text primary)  : {'✓ configured' if has_gemini else '✗ missing — will use Pollinations (free, no key)'}")
    lines.append(f"  HuggingFace (images)   : {'✓ configured' if has_hf else '✗ missing — will use Pollinations images (free)'}")
    lines.append(f"  fal.ai (MP4 video)     : {'✓ configured' if has_fal else '✗ missing — will use animated GIF fallback'}")
    lines.append(f"  OpenRouter (fallback)  : {'✓ configured' if has_openrouter else '✗ not configured'}")

    import logging
    logging.getLogger("ai_content_engine").info("\n".join(lines))
