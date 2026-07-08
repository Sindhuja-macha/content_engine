# Implementation Tasks — AI Content Engine Pro UI
**Version 1.0 · July 2026**

Ordered task list for the full UI/UX refactor of `app.py`.
Each task maps to requirements in `requirements.md` and design tokens in `design.md`.
Tasks are grouped into phases; complete each phase before starting the next.

---

## Phase 1 — CSS Design System Foundation
*Replaces the current ad-hoc CSS block with a structured token-based system.*

- [ ] **T-01** Define all CSS custom properties in a single `:root` block:
  - Dark-mode defaults: `--color-bg`, `--color-surface`, `--color-surface-2`, `--color-border`, `--color-text-primary`, `--color-text-secondary`, `--color-text-muted`
  - Accent tokens: `--color-accent`, `--color-accent-hover`, `--color-accent-soft`, `--color-accent-border`
  - Semantic: `--color-error`, `--color-error-bg`, `--color-warning`, `--color-warning-bg`
  - Gradients: `--gradient-cta`, `--gradient-pro`, `--gradient-sidebar`, `--gradient-hero-glow`, `--gradient-skeleton`
  - Typography: `--font-sans`, `--font-mono`
  - Spacing: `--space-1` through `--space-16`
  - Radius: `--radius-card` (14px), `--radius-box` (10px), `--radius-input` (8px), `--radius-pill` (20px)

- [ ] **T-02** Add a `.light-theme` class override block that swaps all `--color-*` tokens for light-mode values (surfaces, backgrounds, text — accent stays the same)

- [ ] **T-03** Write card CSS: `.card`, `.card-glass`, `.card-accent` — all using CSS variables, not hardcoded hex

- [ ] **T-04** Write badge CSS: `.badge`, `.badge-pro`, `.badge-warn`, `.badge-error`, `.badge-mono`

- [ ] **T-05** Write button CSS: primary gradient, hover lift (`translateY(-2px)`), active snap, focus ring with `outline-offset`

- [ ] **T-06** Write skeleton loader CSS: `.skeleton`, `.skeleton-title`, `.skeleton-text`, `.skeleton-image` with shimmer keyframe animation

- [ ] **T-07** Write verdict box CSS: `.verdict-pass`, `.verdict-fail`, `.warn-flag` — using semantic color variables

- [ ] **T-08** Write micro-interaction keyframes: `fadeInUp`, `slideInLeft`, `scaleIn` — all 200–350ms with `ease-out`

- [ ] **T-09** Write responsive overrides at `768px` and `480px` breakpoints (card padding reduction, font-size clamp, grid collapse)

---

## Phase 2 — Theme Switcher
*Injects a JS-powered dark/light toggle that persists via localStorage.*

- [ ] **T-10** Use `st.components.v1.html()` to inject a small JS snippet that:
  - Reads `localStorage.getItem('theme')` on load (default: `'dark'`)
  - Applies `.light-theme` class to `document.body` if theme is light
  - Exposes a `toggleTheme()` function

- [ ] **T-11** Add a theme toggle pill to the sidebar footer using `st.markdown()`:
  - Two halves: ☀️ Light / 🌙 Dark
  - Active half highlighted with accent background
  - `onclick` calls `toggleTheme()` and updates localStorage

- [ ] **T-12** Verify sidebar always stays dark regardless of theme (`.stSidebar` override in CSS)

---

## Phase 3 — Hero / Landing State
*Replaces the plain `st.info` placeholder with a rich hero section.*

- [ ] **T-13** Detect "no campaign generated yet" state (check `st.session_state.campaign`)

- [ ] **T-14** Render the hero section as an HTML block:
  - Radial glow background div
  - `⚡ AI Content Engine` headline at display size
  - `PRO` badge inline
  - Subtitle: "Generate a complete marketing campaign — tagline, blog, social posts, voiceover, and video — in under 2 minutes."
  - Arrow pointing to sidebar ("👈 Fill in the sidebar and click Generate")

- [ ] **T-15** Render the 3-column feature mini-grid inside the hero:
  - Column 1: 🔍 Self-Critique AI — "Grades every asset. Auto-regenerates weak copy. Max 2 retries."
  - Column 2: 🎙️ Voiceover Ready — "Blog intro adapted to audio-native script + MP3."
  - Column 3: 🔄 Channel Adaptation — "One click rewrites for LinkedIn, TikTok, or Facebook."
  - Each column: card-glass style, icon in 48×48 accent-soft pill, h3 title, body text

- [ ] **T-16** Add responsive collapse: 3-col → 1-col on small viewports using CSS grid

---

## Phase 4 — Progress Bar Upgrade
*Replaces Streamlit's plain progress bar with a styled gradient version.*

- [ ] **T-17** Create a `_progress(pct, label)` helper that renders a custom HTML progress bar:
  - Outer track: `--color-surface-2` background, 6px height, pill radius
  - Inner fill: `--gradient-cta`, width = `{pct}%`, smooth CSS transition
  - Label: right-aligned body-sm text in `--color-text-secondary`

- [ ] **T-18** Replace all `bar.progress(n, text=...)` calls with `_progress(n, label)` helper calls at each pipeline stage

---

## Phase 5 — Social Posts Redesign
*Key change: split social posts from sub-tabs into separate stacked sections.*

- [ ] **T-19** Remove the `st.tabs(["𝕏 Twitter", "📷 Instagram", "in LinkedIn"])` sub-tab widget entirely

- [ ] **T-20** Render three separate social post cards stacked vertically, each with:
  - A platform header row containing:
    - Platform icon + name (e.g., `𝕏 Twitter`, `📷 Instagram`, `in LinkedIn`)
    - Character count badge (e.g., `142 / 280`)
    - A copy-to-clipboard button (💾 or 📋) — uses JS `navigator.clipboard.writeText()`
  - Post body text in a styled text box
  - Platform-specific accent: Twitter/X → sky blue border-left, Instagram → gradient border-left, LinkedIn → blue border-left

- [ ] **T-21** Platform color tokens (left-border accent only, not full background change):
  - Twitter/X: `#1d9bf0`
  - Instagram: `linear-gradient(135deg, #833ab4, #fd1d1d, #fcb045)`
  - LinkedIn: `#0077b5`

- [ ] **T-22** Apply `fadeInUp` animation to each card with 50ms stagger

---

## Phase 6 — Critique Panel Polish

- [ ] **T-23** Add section header with verdict summary badge:
  - All pass: green badge "✅ All assets passed"
  - Any fail/warn: amber badge "⚠️ N assets need attention"

- [ ] **T-24** Expand critique expander automatically if any warning is present; keep collapsed on full pass (already implemented — verify and polish styling)

- [ ] **T-25** Style each verdict row with icon, bold asset name, and issue text in a secondary size

---

## Phase 7 — Voiceover Panel Polish

- [ ] **T-26** Wrap the voiceover section in a `card-glass` container

- [ ] **T-27** Add a row with: 🎙️ icon pill + "Voiceover" heading + provider badge + download button — all in one flex row

- [ ] **T-28** Render `st.audio()` directly below the header row

- [ ] **T-29** Add the script expander with monospace font rendering of the script text

- [ ] **T-30** On audio failure: show a styled fallback box (warn-flag style) with the script text inside

---

## Phase 8 — Channel Adaptation Panel Polish

- [ ] **T-31** Add a section header: "🔄 Multi-Channel Adaptation" with a subtitle caption

- [ ] **T-32** Render the dropdown + Adapt button in a single row (already implemented — restyle to match design system)

- [ ] **T-33** After adaptation, render the three adapted social posts using the same stacked card layout from T-20 (same platform headers, same border-left accents)

- [ ] **T-34** Add a "Comparing original vs adapted" label above the adapted cards

- [ ] **T-35** Persist adapted results in `st.session_state[f"adapted_{channel}"]` (already done — verify)

---

## Phase 9 — Visual Assets Tab Polish

- [ ] **T-36** Add a `card-default` wrapper around the hero image column

- [ ] **T-37** Add a `card-default` wrapper around the video column

- [ ] **T-38** Style download buttons as secondary (outline) buttons, not the same gradient as the Generate CTA

- [ ] **T-39** Add an empty-state illustration slot: if image fails, show a styled placeholder div instead of raw error text

---

## Phase 10 — Export Section Polish

- [ ] **T-40** Wrap the export section in a subtle `card-default` container

- [ ] **T-41** Style "Campaign JSON" as a secondary outline button

- [ ] **T-42** Style "Download ZIP Bundle" as a primary gradient button

---

## Phase 11 — Final Integration & QA

- [ ] **T-43** Run `python -m py_compile app.py` — must pass with no errors

- [ ] **T-44** Visual QA checklist:
  - [ ] Dark theme renders correctly (default)
  - [ ] Light theme toggle works and persists
  - [ ] Hero section shows before generation
  - [ ] All three social post cards appear stacked (not tabbed)
  - [ ] Critique panel auto-expands on warning
  - [ ] Voiceover player renders with audio or script fallback
  - [ ] Channel adaptation renders adapted social cards stacked
  - [ ] Skeleton animations visible during generation
  - [ ] Hover states visible on all buttons and cards
  - [ ] No Python traceback visible on any error path

- [ ] **T-45** Accessibility QA:
  - [ ] Tab through all interactive elements — focus rings visible
  - [ ] All error/warning messages have both icon AND color
  - [ ] Audio player is keyboard-navigable

---

## Dependency Map

```
T-01 → T-02 → T-03..T-08 (CSS foundation must come first)
T-10 → T-11 → T-12       (theme toggle builds on CSS variables)
T-13 → T-14 → T-15 → T-16 (hero section is a single block)
T-17 → T-18               (progress helper before wiring)
T-19 → T-20 → T-21 → T-22 (social redesign is sequential)
T-26..T-30                 (voiceover — independent of social)
T-31..T-35                 (adaptation — depends on T-20 for card style)
T-43..T-45                 (QA — must be last)
```

---

## Estimated Effort

| Phase | Tasks | Effort |
|---|---|---|
| 1 — CSS Foundation | T-01–T-09 | ~45 min |
| 2 — Theme Switcher | T-10–T-12 | ~20 min |
| 3 — Hero Section | T-13–T-16 | ~25 min |
| 4 — Progress Bar | T-17–T-18 | ~15 min |
| 5 — Social Posts | T-19–T-22 | ~30 min |
| 6 — Critique Panel | T-23–T-25 | ~15 min |
| 7 — Voiceover Panel | T-26–T-30 | ~20 min |
| 8 — Adaptation Panel | T-31–T-35 | ~20 min |
| 9 — Visual Assets | T-36–T-39 | ~15 min |
| 10 — Export | T-40–T-42 | ~10 min |
| 11 — QA | T-43–T-45 | ~20 min |
| **Total** | **45 tasks** | **~3.5 hrs** |
