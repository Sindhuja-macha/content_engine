"""video_gen.py — Promotional video pipeline.

Priority order:
  1. fal.ai luma-dream-machine/ray-2 image-to-video  (MP4, needs FAL_KEY + public image URL)
  2. Local render via imageio-ffmpeg                  (MP4, no API, needs imageio installed)
  3. Pillow animated GIF                              (always available, no extra deps)

Public interface:
  build_motion_prompt(product, tagline, tone) -> str
  generate_video(image_path, motion_prompt, image_url=None) -> dict
"""
import io
import logging
import os
import textwrap
import time
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

import config
from utils import save_video

logger = logging.getLogger("ai_content_engine")

# ── Font paths (Windows) ──────────────────────────────────────────────────────
_FONT_BOLD    = "C:/Windows/Fonts/arialbd.ttf"
_FONT_REGULAR = "C:/Windows/Fonts/arial.ttf"

# ── Video settings ────────────────────────────────────────────────────────────
FPS        = 24
DURATION_S = 8
W, H       = 1280, 720
N_FRAMES   = FPS * DURATION_S

# ── Tone → video overlay colour schemes ──────────────────────────────────────
_TONE_OVERLAY: dict = {
    "Premium":  {"bar": (10, 10, 10),    "title": (255, 215, 100), "tag": (220, 200, 160)},
    "Eco":      {"bar": (20, 40, 20),    "title": (180, 220, 140), "tag": (160, 200, 120)},
    "Playful":  {"bar": (30, 10, 50),    "title": (255, 80,  180), "tag": (255, 220,  60)},
    "Luxury":   {"bar": (5,  5,  5),     "title": (212, 175,  55), "tag": (200, 160, 120)},
    "Minimal":  {"bar": (240, 240, 240), "title": (30,  30,  30),  "tag": (80,  80,  80)},
    "Modern":   {"bar": (10, 20, 40),    "title": (100, 180, 255), "tag": (180, 220, 255)},
}

# ── Audience → colour grade adjustments ──────────────────────────────────────
_AUDIENCE_GRADE: dict = {
    "kids":         {"brightness": 1.15, "saturation": 1.30, "contrast": 1.10},
    "teens":        {"brightness": 1.05, "saturation": 1.25, "contrast": 1.20},
    "women":        {"brightness": 1.10, "saturation": 1.10, "contrast": 1.00},
    "men":          {"brightness": 0.95, "saturation": 1.05, "contrast": 1.20},
    "seniors":      {"brightness": 1.10, "saturation": 0.95, "contrast": 0.95},
    "professionals":{"brightness": 1.00, "saturation": 0.90, "contrast": 1.10},
    "fitness":      {"brightness": 1.05, "saturation": 1.35, "contrast": 1.25},
    "eco":          {"brightness": 1.08, "saturation": 1.10, "contrast": 1.00},
    "luxury":       {"brightness": 0.90, "saturation": 0.85, "contrast": 1.15},
    "default":      {"brightness": 1.00, "saturation": 1.00, "contrast": 1.00},
}


def _resolve_audience_grade(audience: str) -> dict:
    """Map free-text audience to the closest grade preset."""
    a = audience.lower()
    if any(w in a for w in ["kid", "child", "toddler", "boy", "girl"]):
        return _AUDIENCE_GRADE["kids"]
    if any(w in a for w in ["teen", "gen z", "genz", "gen-z", "youth", "student", "college", "young"]):
        return _AUDIENCE_GRADE["teens"]
    if any(w in a for w in ["woman", "women", "female", "lady", "ladies", "mom", "mother"]):
        return _AUDIENCE_GRADE["women"]
    if any(w in a for w in ["man", "men", "male", "gentleman", "dad", "father"]):
        return _AUDIENCE_GRADE["men"]
    if any(w in a for w in ["senior", "elderly", "retired", "60", "65", "70", "older"]):
        return _AUDIENCE_GRADE["seniors"]
    if any(w in a for w in ["professional", "executive", "business", "corporate", "b2b", "office"]):
        return _AUDIENCE_GRADE["professionals"]
    if any(w in a for w in ["athlete", "fitness", "gym", "sport", "runner", "workout", "active"]):
        return _AUDIENCE_GRADE["fitness"]
    if any(w in a for w in ["eco", "green", "sustainable", "nature", "organic", "vegan"]):
        return _AUDIENCE_GRADE["eco"]
    if any(w in a for w in ["luxury", "affluent", "premium", "elite", "wealthy"]):
        return _AUDIENCE_GRADE["luxury"]
    return _AUDIENCE_GRADE["default"]


# ═══════════════════════════════════════════════════════════════════════════════
# Public helper
# ═══════════════════════════════════════════════════════════════════════════════

def build_motion_prompt(product: str, tagline: str, tone: str, audience: str = "") -> str:
    """
    Pack product + tagline + tone + audience into a single string for generate_video().
    Format: "product|||tagline|||tone|||audience"
    generate_video() splits on '|||' to drive overlay colours, grading, and scene style.
    """
    import re as _re
    clean = product.split(".")[0].split(",")[0]
    clean = _re.sub(r'(?i)target\s+audience.*', '', clean).strip()
    return f"{clean}|||{tagline}|||{tone}|||{audience}"


# ═══════════════════════════════════════════════════════════════════════════════
# Provider 1 — fal.ai luma-dream-machine/ray-2
# ═══════════════════════════════════════════════════════════════════════════════

def _fal_generate(image_url: str, motion_prompt: str) -> dict:
    """
    Submit image_url to fal-ai/luma-dream-machine/ray-2/image-to-video.
    motion_prompt carries the tone-aware cinematic description.
    """
    if not config.FAL_KEY:
        return {"success": False, "error": "FAL_KEY not configured"}
    if not image_url or not image_url.startswith("http"):
        return {"success": False, "error": f"image_url is not a public URL: {image_url!r}"}

    os.environ.setdefault("FAL_KEY", config.FAL_KEY)

    try:
        import fal_client
    except ImportError:
        return {"success": False, "error": "fal-client not installed (pip install fal-client)"}

    try:
        logger.info("fal.ai: submitting image-to-video job. URL: %s", image_url)
        result = fal_client.subscribe(
            "fal-ai/luma-dream-machine/ray-2/image-to-video",
            arguments={
                "image_url": image_url,
                "prompt": motion_prompt,
                "duration": "5",
            },
        )

        video_url = None
        if isinstance(result, dict):
            video_url = (result.get("video") or {}).get("url")

        if not video_url:
            logger.error("fal.ai: unexpected response shape: %s", result)
            return {"success": False, "error": f"fal.ai response missing video.url: {result}"}

        logger.info("fal.ai: MP4 ready at %s — downloading…", video_url)
        resp = requests.get(video_url, timeout=120)
        if not resp.ok or len(resp.content) < 1024:
            return {"success": False, "error": f"fal.ai video download failed: HTTP {resp.status_code}"}

        logger.info("fal.ai: downloaded %d KB", len(resp.content) // 1024)
        return {"success": True, "data": resp.content}

    except Exception as exc:
        logger.error("fal.ai exception: %s", exc)
        return {"success": False, "error": f"fal.ai exception: {exc}"}


# ═══════════════════════════════════════════════════════════════════════════════
# Provider 2 — local MP4 via imageio-ffmpeg
# ═══════════════════════════════════════════════════════════════════════════════

def _get_font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _load_hero(image_path: str | None) -> Image.Image:
    try:
        if image_path and Path(image_path).exists():
            img = Image.open(image_path).convert("RGB")
            # Slightly oversized so zoom-in never shows black borders
            return img.resize((int(W * 1.15), int(H * 1.15)), Image.LANCZOS)
    except Exception as exc:
        logger.warning("Could not load hero image: %s", exc)
    return Image.new("RGB", (int(W * 1.15), int(H * 1.15)), color=(15, 23, 42))


def _edge_shadow(img: Image.Image) -> Image.Image:
    """Apply a very subtle rectangular edge darkening — no black circle."""
    arr = np.array(img, dtype=np.float32)
    mask = np.ones((H, W), dtype=np.float32)
    fade = 60  # pixels from each edge to fade
    for i in range(fade):
        v = i / fade          # 0.0 at edge → 1.0 at fade boundary
        mask[i, :]  = np.minimum(mask[i, :],  v)   # top
        mask[H-1-i, :] = np.minimum(mask[H-1-i, :], v)  # bottom
        mask[:, i]  = np.minimum(mask[:, i],  v)   # left
        mask[:, W-1-i] = np.minimum(mask[:, W-1-i], v)  # right
    mask = mask[:, :, np.newaxis]  # broadcast over RGB
    arr = np.clip(arr * mask, 0, 255).astype(np.uint8)
    return Image.fromarray(arr)


def _draw_text_overlay(
    frame: Image.Image,
    product: str,
    tagline: str,
    alpha: float,
    overlay_colours: dict,
) -> Image.Image:
    """Draw product title + tagline bar. Colours driven by tone."""
    bar_rgb   = overlay_colours["bar"]
    title_rgb = overlay_colours["title"]
    tag_rgb   = overlay_colours["tag"]

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    bar_h = int(H * 0.30)
    for y in range(bar_h):
        opacity = int(190 * (y / bar_h) * alpha)
        draw.rectangle(
            [(0, H - bar_h + y), (W, H - bar_h + y + 1)],
            fill=(*bar_rgb, opacity),
        )
    font_product = _get_font(_FONT_BOLD, 52)
    product_y = H - bar_h + int(bar_h * 0.18)
    draw.text(
        (60, product_y), product.upper(), font=font_product,
        fill=(*title_rgb, int(255 * alpha)),
    )
    font_tag = _get_font(_FONT_REGULAR, 28)
    wrapped = textwrap.fill(tagline, width=70)
    draw.text(
        (60, product_y + 65), wrapped, font=font_tag,
        fill=(*tag_rgb, int(220 * alpha)),
    )
    result = Image.alpha_composite(frame.convert("RGBA"), overlay)
    return result.convert("RGB")


def _apply_audience_grade(frame: Image.Image, grade: dict) -> Image.Image:
    """Apply brightness, saturation, and contrast adjustments for target audience."""
    frame = ImageEnhance.Brightness(frame).enhance(grade["brightness"])
    frame = ImageEnhance.Color(frame).enhance(grade["saturation"])
    frame = ImageEnhance.Contrast(frame).enhance(grade["contrast"])
    return frame


def _build_frame(
    src: Image.Image,
    t: float,
    product: str,
    tagline: str,
    overlay_colours: dict,
    audience_grade: dict,
) -> np.ndarray:
    sw, sh = src.size
    zoom  = 1.0 + 0.10 * t
    crop_w, crop_h = int(W / zoom), int(H / zoom)
    x0 = (sw - crop_w) // 2
    y0 = (sh - crop_h) // 2
    frame = src.crop((x0, y0, x0 + crop_w, y0 + crop_h)).resize((W, H), Image.LANCZOS)
    frame = _edge_shadow(frame)

    # Apply audience-specific colour grade
    frame = _apply_audience_grade(frame, audience_grade)

    if   t < 0.30: text_alpha = t / 0.30
    elif t < 0.75: text_alpha = 1.0
    else:          text_alpha = (1.0 - t) / 0.25
    frame = _draw_text_overlay(frame, product, tagline, min(max(text_alpha, 0), 1), overlay_colours)

    if   t < 0.12: frame = ImageEnhance.Brightness(frame).enhance(max(t / 0.12, 0.01))
    elif t > 0.88: frame = ImageEnhance.Brightness(frame).enhance(max((1.0 - t) / 0.12, 0.01))

    return np.array(frame, dtype=np.uint8)


def _generate_music_wav(duration_s: int = DURATION_S, sample_rate: int = 44100) -> bytes:
    """
    Generate a simple ambient background music track as raw WAV bytes.
    Uses layered sine waves: pad chord (C, E, G, B) + slow pad swells.
    No external libraries required — pure numpy + struct.
    """
    import struct
    import wave

    t = np.linspace(0, duration_s, int(sample_rate * duration_s), endpoint=False)

    # Pad chord: C3-E3-G3-B3 at low volume
    freqs = [130.81, 164.81, 196.00, 246.94]
    wave_sum = np.zeros_like(t)
    for freq in freqs:
        # Slow amplitude modulation gives a "swell" feel
        swell = 0.5 + 0.5 * np.sin(2 * np.pi * 0.18 * t)
        wave_sum += swell * np.sin(2 * np.pi * freq * t)

    # Add a quiet sub-bass pulse every 2 seconds
    bass_freq = 65.41  # C2
    bass_env  = np.abs(np.sin(np.pi * 0.5 * t))  # pulsing envelope
    wave_sum  += 0.4 * bass_env * np.sin(2 * np.pi * bass_freq * t)

    # Fade in first 1s, fade out last 1s
    fade_len = sample_rate
    wave_sum[:fade_len]  *= np.linspace(0, 1, fade_len)
    wave_sum[-fade_len:] *= np.linspace(1, 0, fade_len)

    # Normalise and convert to 16-bit PCM
    peak = np.max(np.abs(wave_sum))
    if peak > 0:
        wave_sum = wave_sum / peak * 0.35  # keep music quiet under voiceover
    pcm = (wave_sum * 32767).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def _local_mp4(
    image_path: str | None,
    product: str,
    tagline: str,
    overlay_colours: dict,
    audience_grade: dict,
) -> bytes:
    """
    Render all frames and encode to MP4 via imageio-ffmpeg.
    Mixes a generated ambient music track into the audio channel.
    Overlay colours driven by tone; frame colour grade driven by audience.
    """
    import imageio
    import imageio_ffmpeg
    import subprocess

    src = _load_hero(image_path)
    stamp = int(time.time())
    tmp_video = Path("generated") / f"_tmp_silent_{stamp}.mp4"
    tmp_audio = Path("generated") / f"_tmp_music_{stamp}.wav"
    tmp_final = Path("generated") / f"_tmp_{stamp}.mp4"
    tmp_video.parent.mkdir(exist_ok=True)

    # ── Render silent video frames ────────────────────────────────────────────
    writer = imageio.get_writer(
        str(tmp_video), fps=FPS, codec="libx264", quality=8,
        macro_block_size=16,
        ffmpeg_params=["-pix_fmt", "yuv420p"],
    )
    logger.info("Local MP4: rendering %d frames at %dx%d…", N_FRAMES, W, H)
    for i in range(N_FRAMES):
        writer.append_data(
            _build_frame(src, i / (N_FRAMES - 1), product, tagline, overlay_colours, audience_grade)
        )
    writer.close()

    # ── Generate ambient music WAV ────────────────────────────────────────────
    try:
        music_wav = _generate_music_wav(DURATION_S)
        tmp_audio.write_bytes(music_wav)

        ffmpeg_bin = imageio_ffmpeg.get_ffmpeg_exe()
        cmd = [
            ffmpeg_bin, "-y",
            "-i", str(tmp_video),
            "-i", str(tmp_audio),
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            str(tmp_final),
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=60)

        if result.returncode == 0 and tmp_final.exists():
            data = tmp_final.read_bytes()
            logger.info("Local MP4 with music: %d KB", len(data) // 1024)
        else:
            logger.warning("ffmpeg mux failed — returning silent video")
            data = tmp_video.read_bytes()

    except Exception as exc:
        logger.warning("Music mux failed (%s) — returning silent video", exc)
        data = tmp_video.read_bytes()

    for f in (tmp_video, tmp_audio, tmp_final):
        try:
            f.unlink(missing_ok=True)
        except Exception:
            pass

    return data


# ═══════════════════════════════════════════════════════════════════════════════
# Provider 3 — Pillow animated GIF (always available)
# ═══════════════════════════════════════════════════════════════════════════════

def _make_gif(image_path: str | None) -> bytes:
    try:
        if image_path and Path(image_path).exists():
            src = Image.open(image_path).convert("RGB").resize((W, H), Image.LANCZOS)
        else:
            src = Image.new("RGB", (W, H), color=(16, 185, 129))
    except Exception:
        src = Image.new("RGB", (W, H), color=(16, 185, 129))

    n = 20
    frames = []
    for i in range(n):
        t = i / (n - 1)
        scale = 1.0 + 0.20 * t
        nw, nh = int(W / scale), int(H / scale)
        x0, y0 = (W - nw) // 2, (H - nh) // 2
        frame = src.crop((x0, y0, x0 + nw, y0 + nh)).resize((W, H), Image.LANCZOS)
        if t < 0.3:
            frame = ImageEnhance.Brightness(frame).enhance(0.4 + (t / 0.3) * 0.6)
        frames.append(frame.resize((640, 360), Image.LANCZOS))

    buf = io.BytesIO()
    frames[0].save(buf, format="GIF", save_all=True, append_images=frames[1:],
                   loop=0, duration=120, optimize=True)
    return buf.getvalue()


# ═══════════════════════════════════════════════════════════════════════════════
# Public interface
# ═══════════════════════════════════════════════════════════════════════════════

def generate_video(
    image_path: str | None,
    motion_prompt: str,
    image_url: str | None = None,
) -> dict:
    """
    Generate a promotional video. Returns:
        {"success": True,  "data": str (file path), "type": "mp4"|"gif", "provider": str}
        {"success": False, "error": str}

    Parameters
    ----------
    image_path   : local path to hero image (used for local MP4 / GIF fallback)
    motion_prompt: "product|||tagline|||tone|||audience" string (from build_motion_prompt)
    image_url    : public HTTP(S) URL of the hero image — required for fal.ai provider
    """
    # Parse all 4 packed fields
    parts = motion_prompt.split("|||")
    product  = parts[0].strip() if len(parts) > 0 else "Product"
    tagline  = parts[1].strip() if len(parts) > 1 else ""
    tone     = parts[2].strip() if len(parts) > 2 else "Modern"
    audience = parts[3].strip() if len(parts) > 3 else ""

    if not product:
        product = "Product"

    # Resolve tone overlay colours and audience grade
    overlay_colours = _TONE_OVERLAY.get(tone.title(), _TONE_OVERLAY["Modern"])
    audience_grade  = _resolve_audience_grade(audience)

    logger.info("Video: tone=%s audience=%s → colours=%s grade=%s",
                tone, audience or "(default)", overlay_colours, audience_grade)

    stamp = int(time.time())

    # ── Provider 1: fal.ai luma-dream-machine/ray-2 ───────────────────────────
    fal_motion = (
        f"Slow cinematic camera dolly push-in, {config.TONE_STYLE.get(tone, 'modern commercial')} style. "
        f"Professional studio lighting shifting subtly across the product surface. "
        f"Commercial advertisement style, ultra-high texture fidelity."
    )
    if config.FAL_KEY and image_url:
        logger.info("Video: trying fal.ai luma-dream-machine/ray-2…")
        r = _fal_generate(image_url, fal_motion)
        if r["success"]:
            path = save_video(r["data"], f"promo_{stamp}.mp4")
            logger.info("Video: fal.ai MP4 saved — %s (%d KB)", path, len(r["data"]) // 1024)
            return {"success": True, "data": path, "type": "mp4", "provider": "fal.ai luma"}
        logger.warning("Video: fal.ai failed — %s", r["error"])
    elif config.FAL_KEY and not image_url:
        logger.warning("Video: FAL_KEY set but no public image_url provided — skipping fal.ai")

    # ── Provider 2: local imageio-ffmpeg MP4 ─────────────────────────────────
    try:
        import imageio  # noqa: F401
        logger.info("Video: rendering local MP4 via imageio-ffmpeg…")
        mp4_bytes = _local_mp4(image_path, product, tagline, overlay_colours, audience_grade)
        path = save_video(mp4_bytes, f"promo_{stamp}.mp4")
        logger.info("Video: local MP4 saved — %s (%d KB)", path, len(mp4_bytes) // 1024)
        return {"success": True, "data": path, "type": "mp4", "provider": "local ffmpeg"}
    except ImportError:
        logger.warning("Video: imageio not installed — skipping local MP4")
    except Exception as exc:
        logger.error("Video: local MP4 failed — %s", exc)

    # ── Provider 3: Pillow animated GIF ──────────────────────────────────────
    try:
        logger.info("Video: generating animated GIF fallback…")
        gif_bytes = _make_gif(image_path)
        path = save_video(gif_bytes, f"promo_{stamp}.gif")
        logger.info("Video: GIF saved — %s", path)
        return {"success": True, "data": path, "type": "gif", "provider": "animated GIF"}
    except Exception as exc:
        return {"success": False, "error": f"All video providers failed: {exc}"}
