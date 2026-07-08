# ⚡ AI Content Engine

A production-ready Streamlit app that generates a complete marketing campaign from three inputs: **product name**, **target audience**, and **brand tone**.

---

## What It Generates

| Step | Asset | API |
|------|-------|-----|
| 1 | Campaign Tagline | OpenRouter (Gemma 3) |
| 2 | 200-word Blog Introduction | OpenRouter (Gemma 3) |
| 3 | Social Posts (Twitter / Instagram / LinkedIn) | OpenRouter (Gemma 3) |
| 4 | Hero Image | HuggingFace FLUX.1-dev → Pollinations fallback |
| 5 | Promotional Video (8s MP4) | Pollinations Video AI |

All assets are **chained** — each step uses the output of the previous step.

---

## Folder Structure

```
app_techvest/
├── app.py           # Streamlit UI
├── config.py        # Env vars + model constants
├── text_gen.py      # Tagline / Blog / Social via OpenRouter
├── image_gen.py     # Hero image via HuggingFace + Pollinations fallback
├── video_gen.py     # Promo video via Pollinations
├── utils.py         # Shared HTTP helpers, retry, file savers
├── requirements.txt
├── .env.example
├── .env             # Your keys — never commit this
├── generated/       # Output images + videos saved here
└── assets/          # Static assets
```

---

## Installation

```bash
pip install -r requirements.txt
```

---

## API Keys

Copy `.env.example` to `.env` and fill in your keys:

```bash
cp .env.example .env
```

| Key | Where to get it |
|-----|----------------|
| `OPENROUTER_API_KEY` | https://openrouter.ai/keys (free account) |
| `HF_API_KEY` | https://huggingface.co/settings/tokens (free account) |

---

## How to Run

```bash
streamlit run app.py
```

---

## Architecture

```
User Input (Product / Audience / Tone)
          │
          ▼
  generate_tagline()          ← OpenRouter
          │
          ▼
  generate_blog(tagline)      ← OpenRouter
          │
          ▼
  generate_social(tagline)    ← OpenRouter
          │
          ▼
  build_image_prompt()
          │
          ▼
  generate_image()            ← HuggingFace FLUX.1-dev
          │  (fallback)
          ▼
  Pollinations Image API
          │
          ▼
  build_motion_prompt(image)
          │
          ▼
  generate_video()            ← Pollinations Video AI
```

---

## Troubleshooting

| Error | Fix |
|-------|-----|
| `Missing keys in .env` | Add `OPENROUTER_API_KEY` and `HF_API_KEY` to `.env` |
| `401 Unauthorized` | Key is wrong or expired — regenerate it |
| Image shows fallback | HuggingFace model is loading — retried automatically via Pollinations |
| Video generation fails | Pollinations Video API may be slow — wait and retry |
| Social JSON parse error | Model output was malformed — retry or switch to a different model |

---

## Future Improvements

- Add voice-over generation (ElevenLabs free tier)
- PDF campaign report export
- Brand color palette extraction from hero image
- Multi-language campaign support
- Batch campaign generation
- History / saved campaigns via SQLite

---

## Screenshots

> *(Add screenshots of the app here)*

---

## License

MIT
