"""image_gen.py — Hero image via Pollinations (free, no key) → HuggingFace fallback."""
import re
import time
import logging
import requests
import urllib.parse
import config
from utils import save_image

logger = logging.getLogger("ai_content_engine")

NEGATIVE_PROMPT = (
    "text, words, letters, logo, watermark, signature, username, "
    "blurry, low quality, pixelated, jpeg artifacts, distorted, "
    "extra limbs, disfigured, ugly faces, nsfw, overexposed, underexposed, "
    "cartoon, anime, "
    "bottle, jar, cosmetic, cream, perfume, skincare, food, drink, "
    "unrelated objects, wrong product, substituted product"
)

_TONE_VISUALS: dict = {
    "Premium": {
        "style": "luxury editorial product photography",
        "lighting": "dramatic soft-box studio lighting with golden hour rim light",
        "bg": "deep charcoal to midnight-black gradient background",
        "palette": "muted gold, ivory, deep black",
        "mood": "aspirational, polished, high-end",
    },
    "Eco": {
        "style": "natural lifestyle photography, organic aesthetic",
        "lighting": "soft diffused natural window light, golden hour warmth",
        "bg": "lush botanical background with blurred foliage bokeh",
        "palette": "sage green, warm beige, terracotta, ivory",
        "mood": "earthy, authentic, sustainable, warm",
    },
    "Playful": {
        "style": "vibrant 3D product render, bold pop-art aesthetic",
        "lighting": "bright flat lighting, colourful accent lights",
        "bg": "pastel gradient background with geometric confetti elements",
        "palette": "bright coral, electric yellow, sky blue, hot pink",
        "mood": "energetic, fun, youthful, eye-catching",
    },
    "Luxury": {
        "style": "ultra-high-end studio product photography",
        "lighting": "single-source dramatic spotlight, deep shadow play",
        "bg": "black marble or velvet dark backdrop",
        "palette": "jet black, champagne gold, rose gold",
        "mood": "exclusive, prestigious, cinematic, timeless",
    },
    "Minimal": {
        "style": "Apple-inspired minimal product photography",
        "lighting": "soft even diffused light, zero harsh shadows",
        "bg": "pure white or very light grey seamless background",
        "palette": "white, light grey, one accent colour",
        "mood": "clean, modern, breathable, focused",
    },
    "Modern": {
        "style": "contemporary lifestyle product photography",
        "lighting": "cool blue-toned studio lighting, geometric highlights",
        "bg": "clean gradient from slate blue to white",
        "palette": "cool grey, electric blue, white, charcoal",
        "mood": "innovative, sleek, tech-forward, confident",
    },
}

# ── Audience → visual context modifiers ──────────────────────────────────────
# Each entry describes WHO is in or implied by the scene, what setting fits,
# and what visual cues make the image feel tailored to that audience.

def _get_audience_modifiers(audience: str) -> dict:
    """
    Return scene/setting/model cues tailored to the target audience.
    Uses keyword matching so it works for any free-text audience description.
    """
    a = audience.lower()

    # ── Kids / children ───────────────────────────────────────────────────────
    if any(w in a for w in ["kid", "child", "children", "toddler", "boy", "girl", "school"]):
        return {
            "scene": "colourful playroom or outdoor playground setting",
            "model_hint": "cheerful child interacting with the product",
            "colour_bias": "bright primary colours, saturated and joyful",
            "vibe": "innocent, playful, safe, warm",
        }

    # ── Teens / Gen-Z ─────────────────────────────────────────────────────────
    if any(w in a for w in ["teen", "gen z", "genz", "gen-z", "youth", "student", "college", "young adult", "18", "16", "17", "19", "20"]):
        return {
            "scene": "urban street setting, skatepark, or trendy café",
            "model_hint": "confident young person, streetwear style",
            "colour_bias": "neon accents, bold contrast, vibrant and edgy",
            "vibe": "energetic, authentic, rebellious, culturally current",
        }

    # ── Women ─────────────────────────────────────────────────────────────────
    if any(w in a for w in ["woman", "women", "female", "ladies", "lady", "her", "she", "mom", "mother", "wife"]):
        return {
            "scene": "elegant lifestyle setting — bright home interior, boutique, or garden",
            "model_hint": "confident stylish woman in a natural candid moment",
            "colour_bias": "warm rose tones, blush, cream, soft pastels",
            "vibe": "empowering, elegant, warm, aspirational",
        }

    # ── Men ───────────────────────────────────────────────────────────────────
    if any(w in a for w in ["man", "men", "male", "gentleman", "guys", "him", "his", "dad", "father"]):
        return {
            "scene": "modern urban setting, garage, gym, or outdoor landscape",
            "model_hint": "confident man in a dynamic active pose",
            "colour_bias": "deep blues, charcoal, bold neutrals, strong contrast",
            "vibe": "bold, confident, capable, rugged",
        }

    # ── Seniors / older adults ────────────────────────────────────────────────
    if any(w in a for w in ["senior", "elderly", "retired", "60", "65", "70", "older adult", "grandparent", "grandfather", "grandmother"]):
        return {
            "scene": "comfortable home, serene garden, or relaxed outdoor setting",
            "model_hint": "graceful older adult, relaxed and confident",
            "colour_bias": "soft warm earth tones, gentle light, calm palette",
            "vibe": "trustworthy, calm, reliable, dignified",
        }

    # ── Professionals / B2B ───────────────────────────────────────────────────
    if any(w in a for w in ["professional", "executive", "business", "corporate", "b2b", "office", "entrepreneur", "ceo", "manager", "doctor", "lawyer"]):
        return {
            "scene": "sleek modern office, boardroom, or urban rooftop with city skyline",
            "model_hint": "sharp-dressed professional in a productive environment",
            "colour_bias": "cool grey, navy, white, minimal high-contrast",
            "vibe": "authoritative, efficient, sophisticated, trustworthy",
        }

    # ── Fitness / athletes ────────────────────────────────────────────────────
    if any(w in a for w in ["athlete", "fitness", "gym", "sport", "runner", "workout", "active", "health"]):
        return {
            "scene": "dynamic outdoor track, gym, or open mountain trail",
            "model_hint": "athletic person in motion, peak performance moment",
            "colour_bias": "high-energy neon green, electric orange, bold black",
            "vibe": "powerful, energetic, unstoppable, peak performance",
        }

    # ── Eco / sustainability conscious ────────────────────────────────────────
    if any(w in a for w in ["eco", "green", "sustainable", "nature", "environment", "organic", "vegan"]):
        return {
            "scene": "lush natural outdoor environment, forest or organic farm",
            "model_hint": "mindful person in a natural outdoor setting",
            "colour_bias": "earthy greens, natural browns, sky blue, ivory",
            "vibe": "conscious, natural, responsible, peaceful",
        }

    # ── Luxury / affluent ─────────────────────────────────────────────────────
    if any(w in a for w in ["luxury", "affluent", "premium", "elite", "high-end", "wealthy", "millionaire"]):
        return {
            "scene": "penthouse terrace, private yacht, or designer suite",
            "model_hint": "sophisticated person in an exclusive environment",
            "colour_bias": "champagne gold, obsidian black, deep burgundy",
            "vibe": "exclusive, opulent, powerful, timeless",
        }

    # ── Default (general consumers) ───────────────────────────────────────────
    return {
        "scene": "clean lifestyle setting that complements the product",
        "model_hint": "aspirational everyday person interacting naturally with the product",
        "colour_bias": "balanced, appealing, universally attractive palette",
        "vibe": "approachable, positive, aspirational",
    }

def _clean_product_name(product: str) -> str:
    """Extract just the product name, stripping any audience/context suffixes."""
    # Remove anything after first period, comma, or 'Target audience:'
    name = product.split(".")[0].split(",")[0]
    name = re.sub(r'(?i)target\s+audience.*', '', name).strip()
    return name


def _build_negative_for_product(product: str) -> str:
    """
    Build a dynamic negative prompt that explicitly excludes objects
    that AI models commonly hallucinate instead of the actual product.
    The product itself is NEVER in the exclusion list.
    """
    p = product.lower()
    base = (
        "text, words, letters, logo, watermark, signature, username, "
        "blurry, low quality, pixelated, jpeg artifacts, distorted, "
        "extra limbs, disfigured, ugly faces, nsfw, overexposed, underexposed, "
        "cartoon, anime, wrong product, substituted product"
    )

    # Bottles / containers / drinkware — exclude vehicles, electronics, clothing
    if any(w in p for w in ["bottle", "jar", "flask", "mug", "cup", "tumbler",
                              "canteen", "thermos", "jug", "container", "drinkware"]):
        return base + ", car, vehicle, electronics, phone, clothing, shoe, unrelated objects"

    # Vehicles — exclude cosmetics, bottles, food, electronics
    if any(w in p for w in ["car", "bike", "motorcycle", "truck", "suv", "vehicle",
                              "scooter", "bus", "van", "jeep", "sedan", "coupe"]):
        return base + ", bottle, jar, cosmetic, cream, perfume, skincare, food, drink, electronics, clothing"

    # Electronics — exclude vehicles, food, cosmetics
    if any(w in p for w in ["phone", "laptop", "watch", "headphone", "earphone",
                              "tablet", "camera", "smartwatch", "speaker", "tv",
                              "monitor", "keyboard", "mouse", "charger"]):
        return base + ", car, vehicle, food, drink, bottle, cosmetic, clothing"

    # Food & drinks — exclude vehicles, electronics, cosmetics
    if any(w in p for w in ["coffee", "tea", "juice", "food", "drink", "snack",
                              "chocolate", "cake", "water", "beer", "wine",
                              "bread", "pizza", "burger", "ice cream"]):
        return base + ", car, vehicle, phone, laptop, cosmetic, cream, clothing"

    # Cosmetics / skincare / beauty
    if any(w in p for w in ["cream", "serum", "lipstick", "perfume", "lotion",
                              "shampoo", "soap", "skincare", "makeup", "moisturiser",
                              "foundation", "mascara", "blush", "eyeshadow"]):
        return base + ", car, vehicle, food, electronics, clothing, shoe"

    # Clothing / fashion / accessories
    if any(w in p for w in ["shoe", "sneaker", "shirt", "dress", "jacket",
                              "bag", "handbag", "clothing", "apparel", "pants",
                              "jeans", "hoodie", "coat", "watch", "jewellery", "ring"]):
        return base + ", car, vehicle, food, electronics, bottle, cosmetic"

    # Furniture / home goods
    if any(w in p for w in ["chair", "sofa", "table", "lamp", "bed", "shelf",
                              "furniture", "cushion", "rug", "decor"]):
        return base + ", car, vehicle, food, electronics, clothing, cosmetic"

    # Sports / fitness equipment
    if any(w in p for w in ["dumbbell", "gym", "yoga", "mat", "ball", "racket",
                              "equipment", "fitness", "bicycle", "treadmill"]):
        return base + ", car, vehicle, food, cosmetic, clothing unrelated objects"

    # Default — exclude the most common false-positive hallucinations
    # (do NOT include the product itself here)
    return base + ", car, vehicle, cosmetic, food, unrelated objects"


def build_image_prompt(product: str, tone: str, tagline: str, audience: str = "") -> str:
    """
    Build a rich image prompt that varies by BOTH tone and target audience.
    - tone    → controls visual style, lighting, background, colour palette
    - audience → controls scene setting, model cues, colour bias, emotional vibe
    """
    v = _TONE_VISUALS.get(str(tone).title(), _TONE_VISUALS["Modern"])
    a = _get_audience_modifiers(audience)

    # Clean the product name — strip audience/context suffixes
    clean_product = _clean_product_name(product)

    prompt = (
        f"A stunning commercial advertisement photograph of a {clean_product}. "
        f"The {clean_product} is the ONLY hero subject — centred, sharp, and filling the frame. "
        f"This is specifically and ONLY a {clean_product}. Do NOT substitute with any other object. "
        # Tone-driven visuals
        f"Photography style: {v['style']}. "
        f"Lighting: {v['lighting']}. "
        f"Background: {v['bg']}. "
        f"Colour palette: {v['palette']}. "
        f"Overall mood: {v['mood']}. "
        # Audience-driven context
        f"Scene context: {a['scene']}. "
        f"Human element: {a['model_hint']}. "
        f"Colour bias for audience: {a['colour_bias']}. "
        f"Emotional vibe for audience: {a['vibe']}. "
        # Campaign anchor
        f"Campaign tagline: \"{tagline}\". "
        f"Shot on Hasselblad, 85mm lens, shallow depth of field, "
        f"tack-sharp focus on the {clean_product}, ultra high definition 8K, "
        f"16:9 widescreen composition, commercial quality, award-winning ad photography."
    )
    return prompt

def _call_pollinations(prompt: str, negative_prompt: str) -> dict:
    """GET image from Pollinations AI — free, no API key required."""
    try:
        encoded_prompt = urllib.parse.quote(prompt, safe='')
        encoded_negative = urllib.parse.quote(negative_prompt, safe='')
        
        url = (
            f"https://image.pollinations.ai/prompt/{encoded_prompt}"
            f"?width=1280&height=720&model=flux&nologo=true&enhance=true"
            f"&negative={encoded_negative}"
        )
        
        logger.info("Image: trying Pollinations...")
        resp = requests.get(url, timeout=120)
        if resp.ok and len(resp.content) > 1000:
            return {"success": True, "data": resp.content, "url": url}
        return {"success": False, "error": f"Pollinations HTTP {resp.status_code}"}
    except Exception as exc:
        return {"success": False, "error": f"Pollinations exception: {exc}"}


def _call_huggingface(prompt: str, negative_prompt: str) -> dict:
    """Try HuggingFace FLUX models in order."""
    if not config.HF_API_KEY:
        return {"success": False, "error": "HF_TOKEN not set"}

    full_prompt = f"{prompt}, Negative prompt: {negative_prompt}"
    last_error = "No models attempted"
    
    for model in config.HF_IMAGE_MODELS:
        url = config.HF_INFERENCE_URL.format(model=model)
        headers = {"Authorization": f"Bearer {config.HF_API_KEY}"}
        payload = {"inputs": full_prompt, "options": {"wait_for_model": True}}
        try:
            logger.info("Image: trying HuggingFace %s...", model)
            resp = requests.post(url, json=payload, headers=headers, timeout=120)
            
            is_image = "image" in resp.headers.get("Content-Type", "").lower()
            if resp.ok and is_image and len(resp.content) > 1000:
                return {"success": True, "data": resp.content}
            
            last_error = f"HF {model} HTTP {resp.status_code}: {resp.text[:100]}"
            logger.warning("HF %s failed: %s", model, resp.text[:150])
        except Exception as exc:
            last_error = f"HF {model} Exception: {exc}"
            logger.warning("HF %s exception: %s", model, exc)

    return {"success": False, "error": f"All HuggingFace models failed. Last error: {last_error}"}


def generate_image(prompt: str, product: str = "") -> dict:
    """Generate hero image pipeline with dynamic negative prompt based on product type."""
    filename = f"hero_{int(time.time())}.png"
    # Build a product-specific negative prompt
    negative = _build_negative_for_product(product or prompt)

    r = _call_pollinations(prompt, negative)
    if r["success"]:
        path = save_image(r["data"], filename)
        logger.info("Image saved via Pollinations: %s", path)
        return {"success": True, "data": path, "image_url": r.get("url")}
    logger.warning("Pollinations image failed: %s", r["error"])

    r = _call_huggingface(prompt, negative)
    if r["success"]:
        path = save_image(r["data"], filename)
        logger.info("Image saved via HuggingFace: %s", path)
        return {"success": True, "data": path, "image_url": None}
    logger.error("HuggingFace image failed: %s", r["error"])

    return {
        "success": False,
        "error": f"Image generation failed — both Pollinations and HuggingFace unavailable. Details: {r['error']}",
    }