"""app.py — Content Engine Pro
Single-page layout:
  • Generator inputs always visible at the top of the main area.
  • Sidebar asset links switch `current_view` to focus the panel below.
  • All Pro features (Self-Critique, Voiceover, Multi-Channel Adapt) preserved.
"""
import logging
from pathlib import Path

import streamlit as st

import config
from text_gen import generate_text_assets, build_motion_prompt
from image_gen import generate_image, build_image_prompt
from video_gen import generate_video
from voiceover import generate_voiceover
from critique import run_critique_loop
from adapt import adapt_for_channel, SUPPORTED_CHANNELS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# Page config
# ─────────────────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Content Engine Pro",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────────────────────────────────────
# CSS
# ─────────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
/* Input fields — always readable regardless of theme */
.stTextInput input, .stTextArea textarea {
    color: #000000 !important;
    background-color: #ffffff !important;
    font-weight: 500 !important;
}
.stTextInput input::placeholder,
.stTextArea textarea::placeholder {
    color: #555555 !important;
    opacity: 0.85 !important;
}
div[data-baseweb="textarea"] textarea,
div[data-baseweb="input"] input {
    color: #000000 !important;
    background-color: #ffffff !important;
}

/* Sidebar nav buttons — make them look like list items, not blocky buttons */
div[data-testid="stSidebar"] .stButton > button {
    width: 100%;
    text-align: left;
    background: transparent;
    border: none;
    padding: 0.35rem 0.6rem;
    font-size: 0.95rem;
    color: inherit;
    border-radius: 6px;
    transition: background 0.15s;
}
div[data-testid="stSidebar"] .stButton > button:hover {
    background: rgba(128,128,128,0.15);
}

/* Active nav item highlight */
div[data-testid="stSidebar"] .stButton > button.active-nav {
    background: rgba(99,102,241,0.18);
    font-weight: 700;
}

/* Asset panel card */
.asset-panel {
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(128,128,128,0.2);
    border-radius: 12px;
    padding: 1.5rem 2rem;
    margin-top: 0.5rem;
}

/* Status pill badges */
.badge-ready   { color: #22c55e; font-weight: 700; }
.badge-missing { color: #94a3b8; font-weight: 700; }
.badge-warn    { color: #f59e0b; font-weight: 700; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────────────────────────────────────
# Session state — every key declared once with a safe default
# ─────────────────────────────────────────────────────────────────────────────
_DEFAULTS: dict = {
    # UI state
    "current_view":      "overview",   # which asset panel is shown below generator
    "is_generating":     False,
    # generator inputs
    "campaign_prompt":   "",
    "product_name":      "",
    "brand_name":        "",
    "target_audience":   "",
    "tone_selection":    "Modern",
    # text assets
    "tagline":           None,
    "blog_draft":        None,
    "social_posts":      None,   # {"post_1": str, "post_2": str, "post_3": str}
    "product":           None,
    "audience":          None,
    # media assets
    "image_prompt":      None,
    "hero_image_path":   None,
    "motion_prompt":     None,
    "video_path":        None,
    # voiceover
    "voiceover_path":    None,
    "voiceover_script":  None,
    # critique
    "critique_warnings": [],
    # multi-channel adaptation
    "adapted_tagline":   None,
    "adapted_blog":      None,
    "adapted_social":    None,
    "adapted_channel":   None,
}
for _k, _v in _DEFAULTS.items():
    if _k not in st.session_state:
        st.session_state[_k] = _v


# ─────────────────────────────────────────────────────────────────────────────
# Utilities
# ─────────────────────────────────────────────────────────────────────────────
def _exists(path) -> bool:
    """Return True if path is set and the file exists on disk."""
    return bool(path) and Path(str(path)).exists()


def _set_view(view: str):
    """Callback: switch the active asset panel."""
    st.session_state.current_view = view


# ─────────────────────────────────────────────────────────────────────────────
# Generation pipeline
# ─────────────────────────────────────────────────────────────────────────────
def generate_all_assets(product_name: str, target_audience: str, tone: str, brand_name: str = "") -> None:
    """
    Sequential 5-step pipeline, fully driven by the three discrete input fields.
    Results stored in st.session_state so the single-page layout can display them.

    Steps:
      1. Text generation  (tagline · blog · social)
      2. Self-Critique loop  (max 2 retries per failing asset)
      3. Hero image
      4. Promo video
      5. Voiceover
    """
    # Build a unified prompt — include brand name if provided
    brand_part = f" by {brand_name}" if brand_name.strip() else ""
    combined_prompt = f"{product_name}{brand_part}. Target audience: {target_audience}."

    st.session_state.is_generating = True

    # ── 1. Text generation ────────────────────────────────────────────────────
    with st.spinner("✍️  Generating tagline · blog · social posts…"):
        raw = generate_text_assets(combined_prompt, tone)

    # Check for provider failure — show friendly message + retry button, stay alive
    if raw.get("_error"):
        st.session_state.is_generating = False
        st.error(
            "⚠️ **All AI text providers are temporarily rate-limited.** "
            "This usually resolves within 30–60 seconds.\n\n"
            f"```\n{raw['_error']}\n```"
        )
        st.info(
            "💡 **What to do:**\n"
            "- Wait 30–60 seconds and click **Generate Campaign Suite** again\n"
            "- Or add your own OpenRouter API key at https://openrouter.ai/keys\n"
            "- Or add a Gemini API key at https://aistudio.google.com/app/apikey"
        )
        return

    tagline  = raw.get("tagline",  product_name)
    blog     = raw.get("blog_draft", combined_prompt)
    social   = raw.get("social_posts", {"post_1": "", "post_2": "", "post_3": ""})
    product  = raw.get("product",  product_name)
    audience = raw.get("audience", target_audience)

    # ── 2. Self-Critique loop ─────────────────────────────────────────────────
    with st.spinner("🔍  Running self-critique quality check…"):
        try:
            cr = run_critique_loop(
                tagline=tagline, blog=blog, social=social,
                product=product, audience=audience, tone=tone,
            )
            tagline = cr["tagline"]
            blog    = cr["blog"]
            social  = cr["social"]
            st.session_state.critique_warnings = cr.get("warnings", [])
        except Exception as exc:
            logger.warning("Critique loop error (non-fatal): %s", exc)
            st.session_state.critique_warnings = []

    # Persist approved text assets
    st.session_state.tagline      = tagline
    st.session_state.blog_draft   = blog
    st.session_state.social_posts = social
    st.session_state.product      = product_name   # always store clean product_name
    st.session_state.audience     = audience

    # Reset stale adaptation on new generation
    st.session_state.adapted_tagline = None
    st.session_state.adapted_blog    = None
    st.session_state.adapted_social  = None
    st.session_state.adapted_channel = None

    # ── 3. Hero image ─────────────────────────────────────────────────────────
    with st.spinner("🖼️  Generating hero image…"):
        try:
            img_prompt = build_image_prompt(product_name, tone, tagline, target_audience)
            st.session_state.image_prompt = img_prompt
            img_result = generate_image(img_prompt, product_name)
            if isinstance(img_result, dict):
                img_path = img_result.get("data") if img_result.get("success") else None
                if not img_result.get("success"):
                    st.warning(f"Image warning: {img_result.get('error')}")
            else:
                img_path = img_result
            st.session_state.hero_image_path = img_path
        except Exception as exc:
            st.error(f"Image generation failed: {exc}")
            logger.exception("Image generation error")
            st.session_state.is_generating = False
            return

    # ── 4. Promo video ────────────────────────────────────────────────────────
    with st.spinner("🎬  Rendering promo video…"):
        try:
            mot_prompt = build_motion_prompt(product_name, tagline, tone, target_audience)
            st.session_state.motion_prompt = mot_prompt
            vid_result = generate_video(st.session_state.hero_image_path, mot_prompt)
            if isinstance(vid_result, dict):
                video_path = vid_result.get("data") if vid_result.get("success") else None
                if not vid_result.get("success"):
                    logger.warning("Video warning: %s", vid_result.get("error"))
            else:
                video_path = vid_result
            st.session_state.video_path = video_path
        except Exception as exc:
            logger.warning("Video generation error (non-fatal): %s", exc)
            st.session_state.video_path = None

    # ── 5. Voiceover ──────────────────────────────────────────────────────────
    with st.spinner("🔊  Synthesising voiceover…"):
        try:
            vo = generate_voiceover(blog)
            st.session_state.voiceover_script = vo.get("script")
            if vo.get("success"):
                st.session_state.voiceover_path = vo.get("audio_path")
            else:
                st.warning(vo.get("error", "Voiceover audio synthesis failed."))
                st.session_state.voiceover_path = None
        except Exception as exc:
            logger.warning("Voiceover error (non-fatal): %s", exc)
            st.session_state.voiceover_path = None

    st.session_state.is_generating = False
    st.session_state.current_view  = "overview"   # jump to overview after generation
    st.success("✅  Campaign suite generated successfully!")


# ═════════════════════════════════════════════════════════════════════════════
# SIDEBAR — always visible, nav buttons switch current_view
# ═════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.markdown("## ⚡ Content Engine Pro")
    st.markdown("---")

    # Status badges next to each asset name
    def _badge(has_it: bool, warn: bool = False) -> str:
        if warn:   return "🟡"
        if has_it: return "🟢"
        return "⚪"

    has_text  = bool(st.session_state.tagline)
    has_img   = _exists(st.session_state.hero_image_path)
    has_vid   = _exists(st.session_state.video_path)
    has_vo    = bool(st.session_state.voiceover_script)
    has_adapt = bool(st.session_state.adapted_tagline)

    warn_assets = {w["asset"] for w in st.session_state.critique_warnings}

    st.markdown("**📦 Output Assets**")

    # Each button sets current_view and triggers a rerun
    NAV_ITEMS = [
        ("overview",  "📋 Campaign Overview"),
        ("tagline",   f"{_badge(has_text, 'tagline' in warn_assets)}  📌 Campaign Tagline"),
        ("blog",      f"{_badge(has_text, 'blog' in warn_assets)}  📝 Blog Introduction"),
        ("social",    f"{_badge(has_text, 'social' in warn_assets)}  👥 Social Posts"),
        ("image",     f"{_badge(has_img)}  🖼️ Hero Image"),
        ("video",     f"{_badge(has_vid)}  🎬 Promotional Video"),
        ("voiceover", f"{_badge(has_vo)}  🎙️ Voiceover MP3"),
    ]

    for view_key, label in NAV_ITEMS:
        # Highlight active item
        is_active = st.session_state.current_view == view_key
        button_label = f"**{label}**" if is_active else label
        if st.button(button_label, key=f"nav_{view_key}"):
            _set_view(view_key)
            st.rerun()

    st.markdown("---")
    st.markdown("**🛠️ Tools**")

    if st.button("🌐  Multi-Channel Adapt", key="nav_adapt"):
        _set_view("adapt")
        st.rerun()

    # Critique warnings badge
    if st.session_state.critique_warnings:
        st.markdown("---")
        st.warning(f"⚠️ {len(st.session_state.critique_warnings)} asset(s) flagged by critic")
        for w in st.session_state.critique_warnings:
            st.caption(f"• **{w['asset']}**: {w['issue']}")

    st.markdown("---")
    st.caption("🟢 Ready  🟡 Flagged  ⚪ Not generated")


# ═════════════════════════════════════════════════════════════════════════════
# MAIN AREA — Generator inputs (always visible at top)
# ═════════════════════════════════════════════════════════════════════════════
st.markdown("## ⚡ Content Engine Pro")
st.caption("Enter your product details below, then click **Generate**. Use the sidebar to explore each output asset.")
st.markdown("---")

# Row 1: Product Name + Brand Name (optional)
col_prod, col_brand = st.columns([2, 2])

with col_prod:
    product_name = st.text_input(
        "Product Name ✱",
        value=st.session_state.product_name,
        placeholder="e.g. Titan X Pro Smartwatch",
        key="input_product",
    )
    st.session_state.product_name = product_name

with col_brand:
    brand_name = st.text_input(
        "Brand Name (optional)",
        value=st.session_state.brand_name,
        placeholder="e.g. AquaForce, Nike, Tesla…",
        key="input_brand",
    )
    st.session_state.brand_name = brand_name

# Row 2: Target Audience + Brand Tone
col_aud, col_tone = st.columns([2, 1])

with col_aud:
    target_audience = st.text_input(
        "Target Audience ✱",
        value=st.session_state.target_audience,
        placeholder="e.g. Deep-sea divers aged 28–45",
        key="input_audience",
    )
    st.session_state.target_audience = target_audience

with col_tone:
    tone_options = ["Modern", "Premium", "Eco", "Playful", "Luxury", "Minimal"]
    st.session_state.tone_selection = st.selectbox(
        "Brand Tone",
        tone_options,
        index=tone_options.index(st.session_state.tone_selection),
        key="input_tone",
    )

st.markdown("")
if st.button(
    "🚀  Generate Campaign Suite",
    type="primary",
    disabled=st.session_state.is_generating,
):
    if not product_name.strip():
        st.warning("Please enter a Product Name.")
    elif not target_audience.strip():
        st.warning("Please enter a Target Audience.")
    else:
        generate_all_assets(product_name, target_audience, st.session_state.tone_selection, brand_name)
        st.rerun()

st.markdown("---")


# ═════════════════════════════════════════════════════════════════════════════
# ASSET PANELS — rendered below the generator based on current_view
# ═════════════════════════════════════════════════════════════════════════════
view = st.session_state.current_view

# ── Overview ──────────────────────────────────────────────────────────────────
if view == "overview":
    if not st.session_state.tagline:
        st.info("👆 Fill in the fields above and click **Generate Campaign Suite** to begin.")
    else:
        st.subheader("📋 Campaign Overview")

        # Critique warnings banner
        if st.session_state.critique_warnings:
            for w in st.session_state.critique_warnings:
                st.warning(f"⚠️ **{w['asset'].title()}** flagged by critic: {w['issue']}")

        # Tagline hero
        st.markdown(f"### 📌 Tagline")
        st.info(f'"{st.session_state.tagline}"')

        # Two-column: text left, image right
        c_text, c_media = st.columns([1, 1], gap="large")

        with c_text:
            st.markdown("#### 📝 Blog Introduction")
            st.markdown(st.session_state.blog_draft or "—")

            st.markdown("#### 👥 Social Posts")
            sp = st.session_state.social_posts or {}
            for key, platform in [("post_1", "🐦 Twitter/X"), ("post_2", "📸 Instagram"), ("post_3", "💼 LinkedIn")]:
                with st.expander(platform):
                    st.write(sp.get(key, "—"))

        with c_media:
            st.markdown("#### 🖼️ Hero Image")
            if _exists(st.session_state.hero_image_path):
                st.image(str(st.session_state.hero_image_path), use_column_width=True)
            else:
                st.caption("Image not available.")

            st.markdown("#### 🎬 Promo Video")
            if _exists(st.session_state.video_path):
                st.video(str(st.session_state.video_path))
            else:
                st.caption("Video not available.")

            st.markdown("#### 🎙️ Voiceover")
            if _exists(st.session_state.voiceover_path):
                st.audio(str(st.session_state.voiceover_path))
            elif st.session_state.voiceover_script:
                st.caption("Script generated (audio unavailable — see Voiceover panel).")
            else:
                st.caption("Voiceover not available.")

# ── Campaign Tagline ──────────────────────────────────────────────────────────
elif view == "tagline":
    st.subheader("📌 Campaign Tagline")
    if not st.session_state.tagline:
        st.info("Generate a campaign first.")
    else:
        for w in st.session_state.critique_warnings:
            if w["asset"] == "tagline":
                st.warning(f"⚠️ Critic flagged: {w['issue']}")

        st.markdown(f"## \"{st.session_state.tagline}\"")

        if st.session_state.adapted_tagline and st.session_state.adapted_channel:
            st.markdown("---")
            st.markdown(f"#### Adapted for **{st.session_state.adapted_channel}**")
            st.success(f'"{st.session_state.adapted_tagline}"')

# ── Blog Introduction ─────────────────────────────────────────────────────────
elif view == "blog":
    st.subheader("📝 Blog Introduction")
    if not st.session_state.blog_draft:
        st.info("Generate a campaign first.")
    else:
        for w in st.session_state.critique_warnings:
            if w["asset"] == "blog":
                st.warning(f"⚠️ Critic flagged: {w['issue']}")

        if st.session_state.adapted_blog and st.session_state.adapted_channel:
            tab_orig, tab_adapted = st.tabs(
                ["Original", f"Adapted: {st.session_state.adapted_channel}"]
            )
            with tab_orig:
                st.markdown(st.session_state.blog_draft)
            with tab_adapted:
                st.markdown(st.session_state.adapted_blog)
        else:
            st.markdown(st.session_state.blog_draft)

# ── Social Posts ──────────────────────────────────────────────────────────────
elif view == "social":
    st.subheader("👥 Social Posts (Twitter / Instagram / LinkedIn)")
    if not st.session_state.social_posts:
        st.info("Generate a campaign first.")
    else:
        for w in st.session_state.critique_warnings:
            if w["asset"] == "social":
                st.warning(f"⚠️ Critic flagged: {w['issue']}")

        platforms = {
            "post_1": "🐦 Twitter / X",
            "post_2": "📸 Instagram",
            "post_3": "💼 LinkedIn",
        }

        if st.session_state.adapted_social and st.session_state.adapted_channel:
            tab_orig, tab_adapted = st.tabs(
                ["Original", f"Adapted: {st.session_state.adapted_channel}"]
            )
            with tab_orig:
                for key, platform in platforms.items():
                    st.markdown(f"#### {platform}")
                    st.write(st.session_state.social_posts.get(key, "—"))
                    st.markdown("---")
            with tab_adapted:
                for key, platform in platforms.items():
                    st.markdown(f"#### {platform}")
                    st.write(st.session_state.adapted_social.get(key, "—"))
                    st.markdown("---")
        else:
            for key, platform in platforms.items():
                st.markdown(f"#### {platform}")
                st.write(st.session_state.social_posts.get(key, "—"))
                st.markdown("---")

# ── Hero Image ────────────────────────────────────────────────────────────────
elif view == "image":
    st.subheader("🖼️ Hero Image")
    if not st.session_state.hero_image_path:
        st.info("Generate a campaign first.")
    elif _exists(st.session_state.hero_image_path):
        st.image(str(st.session_state.hero_image_path), use_column_width=True)
        if st.session_state.image_prompt:
            with st.expander("📋 Image prompt used"):
                st.code(st.session_state.image_prompt)
    else:
        st.error(f"File not found: {st.session_state.hero_image_path}")

# ── Promotional Video ─────────────────────────────────────────────────────────
elif view == "video":
    st.subheader("🎬 Promotional Video")
    if not st.session_state.video_path:
        st.info("Generate a campaign first.")
    elif _exists(st.session_state.video_path):
        st.video(str(st.session_state.video_path))
        if st.session_state.motion_prompt:
            with st.expander("📋 Motion prompt used"):
                st.code(st.session_state.motion_prompt)
    else:
        st.error(f"File not found: {st.session_state.video_path}")


# ── Voiceover ─────────────────────────────────────────────────────────────────
elif view == "voiceover":
    st.subheader("🎙️ Voiceover MP3")
    st.caption("Blog intro adapted to a short voiceover script, then synthesised to audio.")

    if not st.session_state.voiceover_script and not st.session_state.voiceover_path:
        st.info("Generate a campaign first.")
    else:
        if st.session_state.voiceover_script:
            st.markdown("#### Voiceover Script")
            st.markdown(
                "> " + st.session_state.voiceover_script.replace(
                    "\n", "  \n> "
                )
            )
            st.markdown("---")

        if _exists(st.session_state.voiceover_path):
            st.markdown("#### Audio Track")
            st.audio(str(st.session_state.voiceover_path))
        else:
            st.warning(
                "Audio file was not generated (FAL_KEY not set or all TTS providers failed). "
                "Use the script above with any TTS tool."
            )

        st.markdown("---")
        if st.button("🔄 Re-generate Voiceover", disabled=st.session_state.is_generating):
            src = st.session_state.blog_draft or ""
            if not src:
                st.warning("No blog draft to synthesise from.")
            else:
                with st.spinner("🔊 Re-synthesising…"):
                    try:
                        vo = generate_voiceover(src)
                        st.session_state.voiceover_script = vo.get("script")
                        if vo.get("success"):
                            st.session_state.voiceover_path = vo.get("audio_path")
                            st.success("Voiceover re-generated!")
                        else:
                            st.warning(vo.get("error", "Audio synthesis failed."))
                            st.session_state.voiceover_path = None
                    except Exception as exc:
                        st.error(f"Voiceover error: {exc}")
                st.rerun()

# ── Multi-Channel Adaptation ──────────────────────────────────────────────────
elif view == "adapt":
    st.subheader("🌐 Multi-Channel Adaptation")
    st.caption(
        "Rewrite the **tagline, blog, and social posts** for a specific channel. "
        "Hero image and promo video are **not** re-generated."
    )

    if not st.session_state.tagline:
        st.info("Generate a campaign first.")
    else:
        col_sel, col_btn = st.columns([3, 1])
        with col_sel:
            selected_channel = st.selectbox(
                "Target Channel",
                SUPPORTED_CHANNELS,
                index=SUPPORTED_CHANNELS.index(st.session_state.adapted_channel)
                if st.session_state.adapted_channel in SUPPORTED_CHANNELS else 0,
                key="adapt_channel_select",
            )
        with col_btn:
            st.markdown("<br>", unsafe_allow_html=True)   # vertical align
            run_adapt = st.button(
                f"⚡ Adapt",
                type="primary",
                disabled=st.session_state.is_generating,
            )

        if run_adapt:
            with st.spinner(f"Adapting for {selected_channel}…"):
                try:
                    result = adapt_for_channel(
                        tagline=st.session_state.tagline,
                        blog=st.session_state.blog_draft or "",
                        social=st.session_state.social_posts or {},
                        channel=selected_channel,
                    )
                    if result["success"]:
                        st.session_state.adapted_tagline = result["tagline"]
                        st.session_state.adapted_blog    = result["blog"]
                        st.session_state.adapted_social  = result["social"]
                        st.session_state.adapted_channel = result["channel"]
                        st.success(f"✅ Adapted for {selected_channel}!")
                    else:
                        st.error(f"Adaptation failed: {result.get('error')}")
                except Exception as exc:
                    st.error(f"Adaptation error: {exc}")
                    logger.exception("Channel adaptation error")
            st.rerun()

        # Results — side-by-side comparison
        if (
            st.session_state.adapted_channel == selected_channel
            and st.session_state.adapted_tagline
        ):
            st.markdown("---")
            st.markdown(f"#### Results for: **{selected_channel}**")

            col_o, col_a = st.columns(2, gap="large")

            with col_o:
                st.markdown("**Original Tagline**")
                st.info(st.session_state.tagline)
                st.markdown("**Original Blog**")
                blog_preview = (st.session_state.blog_draft or "")
                st.markdown(blog_preview[:400] + ("…" if len(blog_preview) > 400 else ""))

            with col_a:
                st.markdown(f"**{selected_channel} Tagline**")
                st.success(st.session_state.adapted_tagline)
                st.markdown(f"**{selected_channel} Blog**")
                adp_preview = (st.session_state.adapted_blog or "")
                st.markdown(adp_preview[:400] + ("…" if len(adp_preview) > 400 else ""))

            st.markdown("---")
            st.markdown("#### Social Posts — Side by Side")
            platforms = {
                "post_1": "🐦 Twitter / X",
                "post_2": "📸 Instagram",
                "post_3": "💼 LinkedIn",
            }
            orig_s  = st.session_state.social_posts or {}
            adapt_s = st.session_state.adapted_social or {}

            for key, platform in platforms.items():
                with st.expander(platform, expanded=True):
                    co, ca = st.columns(2)
                    co.markdown("**Original**")
                    co.write(orig_s.get(key, "—"))
                    ca.markdown(f"**{selected_channel}**")
                    ca.write(adapt_s.get(key, "—"))

            st.markdown("---")
            st.caption("🖼️ Hero image and 🎬 promo video are unchanged — click their sidebar links to view.")
