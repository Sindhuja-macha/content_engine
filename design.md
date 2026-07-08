# Design Specification — AI Content Engine Pro
**Version 1.0 · July 2026**

---

## 1. Design Philosophy

The UI must communicate *trust, intelligence, and speed* — the three qualities a marketer needs from an AI campaign tool. Visual language borrows from modern SaaS dashboards (Linear, Vercel, Raycast): dark sidebar authority, bright emerald accent energy, crisp typographic hierarchy, and glassmorphism surfaces that feel layered without being heavy.

---

## 2. Technology Stack

| Layer | Choice | Rationale |
|---|---|---|
| Framework | Streamlit 1.35 | Existing codebase — no scaffold change |
| Styling | `st.markdown(unsafe_allow_html=True)` + injected CSS | Only viable custom styling path in Streamlit |
| Fonts | Google Fonts CDN (Inter + JetBrains Mono) | Zero install, widely cached |
| Icons | Unicode emoji + SVG inlined in HTML strings | No JS dependency |
| Theme switching | CSS custom properties + JS `localStorage` via `st.components.v1.html` | Light/dark toggle without page reload |

---

## 3. Color Palette

### 3.1 Base — Slate Neutral

| Token | Hex | Usage |
|---|---|---|
| `--color-bg` | `#0f172a` (dark) / `#f8fafc` (light) | App background |
| `--color-surface` | `#1e293b` (dark) / `#ffffff` (light) | Cards, sidebar, expanders |
| `--color-surface-2` | `#334155` (dark) / `#f1f5f9` (light) | Hover states, nested cards |
| `--color-border` | `#334155` (dark) / `#e2e8f0` (light) | All dividers and card borders |
| `--color-text-primary` | `#f1f5f9` (dark) / `#0f172a` (light) | Headings, strong labels |
| `--color-text-secondary` | `#94a3b8` (dark) / `#64748b` (light) | Captions, meta text |
| `--color-text-muted` | `#475569` (dark) / `#94a3b8` (light) | Placeholder, disabled |

### 3.2 Accent — Electric Emerald

| Token | Hex | Usage |
|---|---|---|
| `--color-accent` | `#10b981` | Primary buttons, active tabs, tagline text |
| `--color-accent-hover` | `#059669` | Button hover, link hover |
| `--color-accent-soft` | `#d1fae5` (light) / `#064e3b` (dark) | Verdict-pass background, soft badges |
| `--color-accent-border` | `#6ee7b7` | Pass verdict border, focus rings |

### 3.3 Semantic Colors

| Token | Hex | Usage |
|---|---|---|
| `--color-error` | `#f43f5e` | Error text |
| `--color-error-bg` | `#fff1f2` (light) / `#4c0519` (dark) | Error card background |
| `--color-warning` | `#f59e0b` | Warning flags |
| `--color-warning-bg` | `#fffbeb` (light) / `#451a03` (dark) | Warning card background |
| `--color-info` | `#6366f1` | Pro badge, info highlights |

### 3.4 Gradient Palette

```css
/* Primary CTA */
--gradient-cta: linear-gradient(135deg, #10b981 0%, #059669 100%);

/* Pro badge */
--gradient-pro: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%);

/* Dark sidebar */
--gradient-sidebar: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);

/* Hero section glow */
--gradient-hero-glow: radial-gradient(ellipse 80% 50% at 50% -20%,
  rgba(16,185,129,0.15) 0%, transparent 60%);

/* Skeleton shimmer */
--gradient-skeleton: linear-gradient(90deg,
  #1e293b 25%, #334155 50%, #1e293b 75%);
```

---

## 4. Typography

### 4.1 Font Stack

```css
--font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
--font-mono: 'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace;
```

### 4.2 Type Scale

| Role | Size | Weight | Line Height | Letter Spacing | Usage |
|---|---|---|---|---|---|
| `display` | 3rem (48px) | 800 | 1.1 | -0.03em | Hero headline |
| `h1` | 2rem (32px) | 800 | 1.2 | -0.02em | Page title |
| `h2` | 1.5rem (24px) | 700 | 1.3 | -0.01em | Section headings |
| `h3` | 1.125rem (18px) | 700 | 1.4 | 0 | Card headings |
| `body-lg` | 1rem (16px) | 400 | 1.75 | 0 | Blog content |
| `body` | 0.9375rem (15px) | 400 | 1.7 | 0 | Default text |
| `body-sm` | 0.875rem (14px) | 400 | 1.6 | 0 | Captions, meta |
| `label` | 0.6875rem (11px) | 700 | 1 | 0.07em | Card labels, badges |
| `mono` | 0.875rem (14px) | 400 | 1.6 | 0 | Code, JSON output |

### 4.3 Visual Hierarchy Rules

1. Card labels are ALL CAPS + widest letter-spacing — creates clear section anchoring
2. Tagline is always `display` size in `--color-accent` — the emotional peak of the page
3. Body text never exceeds `65ch` line width — maintains reading comfort
4. Secondary text is always at least 2 steps dimmer than primary on the same surface

---

## 5. Spacing & Layout System

### 5.1 Base Unit: 4px

| Token | px | rem | Usage |
|---|---|---|---|
| `--space-1` | 4 | 0.25 | Micro gaps |
| `--space-2` | 8 | 0.5 | Tight inline spacing |
| `--space-3` | 12 | 0.75 | Button padding vertical |
| `--space-4` | 16 | 1 | Card inner padding small |
| `--space-6` | 24 | 1.5 | Card inner padding standard |
| `--space-8` | 32 | 2 | Section gaps |
| `--space-12` | 48 | 3 | Major section breaks |
| `--space-16` | 64 | 4 | Hero vertical padding |

### 5.2 Breakpoints

| Name | Min Width | Layout Change |
|---|---|---|
| `sm` | 640px | Single column unlocks 2-col |
| `md` | 768px | Sidebar visible |
| `lg` | 1024px | 3-column feature grid |
| `xl` | 1280px | Max content width cap |

### 5.3 Grid

- Content max-width: `1200px` centered
- Feature grid: `repeat(3, 1fr)` → `repeat(2, 1fr)` (md) → `1fr` (sm)
- Social post tabs: always full width inside their column

---

## 6. Component Library

### 6.1 Cards

Three card variants sharing the same base structure:

```
┌─────────────────────────────────────────┐
│  LABEL TEXT (ALL CAPS, muted)           │  ← card-label
│                                         │
│  Main content area                      │  ← card-body
│                                         │
│  [Optional footer / meta row]           │  ← card-footer
└─────────────────────────────────────────┘
```

| Variant | Border | Background | Shadow | Use |
|---|---|---|---|---|
| `card-default` | 1px `--color-border` | `--color-surface` | `0 2px 10px rgba(0,0,0,0.06)` | General content |
| `card-glass` | 1px `rgba(255,255,255,0.08)` | `rgba(255,255,255,0.03)` + backdrop-blur(12px) | `0 4px 24px rgba(0,0,0,0.15)` | Feature highlights |
| `card-accent` | 1px `--color-accent-border` | `--color-accent-soft` | none | Pass verdicts, success states |

Border radius: `14px` for cards, `10px` for nested boxes, `8px` for inputs, `20px` for pills/badges.

### 6.2 Buttons

```
Primary:   gradient-cta bg · white text · 10px radius · 700 weight
           hover: translateY(-1px) + stronger shadow + slightly lighter bg
           active: translateY(0) + shadow compress
           focus: 3px offset ring in --color-accent-border

Secondary: transparent bg · accent-colored border · accent text
           hover: accent-soft background fill

Ghost:     no border · muted text
           hover: surface-2 background
```

All buttons: `transition: all 150ms ease` for snappy feel.

### 6.3 Badges & Pills

```
.badge        → emerald pill (provider labels, char counts)
.badge-pro    → indigo→violet gradient (PRO label)
.badge-warn   → amber background (warning state)
.badge-error  → rose background (error state)
.badge-mono   → monospace font (model names, file names)
```

### 6.4 Verdict Boxes (Critique Panel)

```
Pass:  --color-accent-soft bg · --color-accent-border border · checkmark icon
Fail:  --color-error-bg · rose border · X icon
Warn:  --color-warning-bg · amber border · ⚠️ icon · expandable issue text
```

### 6.5 Skeleton Loader

Animated shimmer placeholder for cards while generation runs:

```css
.skeleton {
  background: var(--gradient-skeleton);
  background-size: 200% 100%;
  animation: skeleton-shimmer 1.5s infinite;
  border-radius: 8px;
}
@keyframes skeleton-shimmer {
  0%   { background-position: -200% 0; }
  100% { background-position: 200% 0; }
}
```

Skeleton variants: `.skeleton-title` (2rem tall), `.skeleton-text` (1rem, 3 lines), `.skeleton-image` (240px tall).

### 6.6 Progress Bar

Replaces Streamlit's default bar with a styled gradient track:

```
Track:  --color-surface-2 bg · full width · 6px height · pill radius
Fill:   --gradient-cta · transitions width smoothly · glow shadow
Label:  body-sm · --color-text-secondary · right-aligned
```

### 6.7 Audio Player

Custom-styled wrapper over Streamlit's `st.audio`:

```
Container: card-glass · flex row · align center · gap 16px
Icon:      🎙️ in 40×40 accent-soft pill
Waveform:  static decorative SVG bars (no real waveform data needed)
Controls:  native browser audio element (Streamlit st.audio output)
Provider:  .badge-mono bottom-right
```

### 6.8 Theme Toggle

Small pill button in the sidebar footer:

```
☀️ Light  ←→  🌙 Dark
Pill with active half highlighted in --color-accent
Persists to localStorage via injected JS
```

---

## 7. Sidebar Design

```
┌──────────────────────┐
│  ⚡ AI Content Engine │  ← logo row (h2 weight)
│  [PRO badge]         │  ← inline badge-pro
│  ─────────────────── │
│  🏷️ Product Name     │  ← labeled text input
│  🎯 Target Audience  │
│  🎨 Brand Tone       │  ← styled selectbox
│                      │
│  [⚡ Generate]        │  ← full-width gradient CTA
│  ─────────────────── │
│  ℹ️ Provider status   │  ← monospace caption stack
│                      │
│  ─────────────────── │
│  ☀️ Light  🌙 Dark    │  ← theme toggle pill (footer)
└──────────────────────┘
```

Sidebar background: `--gradient-sidebar` (dark, always — it's a dark panel regardless of theme).

---

## 8. Main Content Layout

### 8.1 Hero Banner (top of main area, before results)

Shown when no campaign has been generated yet.

```
┌──────────────────────────────────────────────────────┐
│  [Hero glow background]                              │
│                                                      │
│  ⚡  AI Content Engine Pro                           │  ← display size
│  Generate complete marketing campaigns in seconds    │  ← subtitle
│                                                      │
│  [⚡ Generate Campaign ▶]   [See how it works →]    │  ← CTA duo
│                                                      │
│  ┌──────────────────────────────────────────────┐   │
│  │  [Product mockup / feature highlight grid]   │   │  ← 3-col feature mini-grid
│  └──────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────┘
```

### 8.2 Feature Mini-Grid (inside hero, 3 columns)

| Icon | Title | Body |
|---|---|---|
| 🔍 | Self-Critique AI | Grades every asset. Auto-regenerates weak copy. |
| 🎙️ | Voiceover Ready | Blog intro adapted to audio-native script + MP3. |
| 🔄 | Channel Adaptation | One click rewrites for LinkedIn, TikTok, or Facebook. |

### 8.3 Results Area (after generation)

```
Tab: [📝 Text Assets]  [🎨 Visual Assets]
     ──────────────────────────────────────

  📝 Text Assets tab:
  ┌─ 🔍 Self-Critique Report (expander) ──────────────────┐
  │  ✅ Tagline: passed  ✅ Blog: passed  ✅ Social: passed │
  └────────────────────────────────────────────────────────┘

  ┌─ ✨ CAMPAIGN TAGLINE ──────────────────────────────────┐
  │  [Tagline text in display size + accent color]         │
  └────────────────────────────────────────────────────────┘

  ┌─ 📰 BLOG INTRODUCTION ─────────────────────────────────┐
  │  [Blog body text, 1.75 line-height]                    │
  └────────────────────────────────────────────────────────┘

  ┌─ 🎙️ VOICEOVER ─────────────────────────────────────────┐
  │  [Badge: provider]  [Audio player]  [⬇ MP3]            │
  │  [Script expander]                                      │
  └────────────────────────────────────────────────────────┘

  ── 📲 Social Posts ──
  [𝕏 Twitter] [📷 Instagram] [in LinkedIn]   ← sub-tabs

  ── 🔄 Multi-Channel Adaptation ──
  [Dropdown: B2B LinkedIn ▼]  [🔄 Adapt]
  [Adapted results rendered below on click]
```

---

## 9. Motion & Micro-interactions

| Element | Interaction | Effect |
|---|---|---|
| All cards | Mount | `fadeInUp` 300ms ease-out, staggered 50ms per card |
| CTA Button | Hover | `translateY(-2px)` + shadow lift |
| CTA Button | Active | `translateY(0)` snap back |
| Badges | Mount | `scaleIn` 200ms |
| Verdict boxes | Mount | `slideInLeft` 250ms |
| Skeleton → content | Transition | Crossfade 400ms |
| Tab switch | Active indicator | Slide underline 200ms |
| Theme toggle | Click | Background color transition 300ms |
| Progress bar fill | Step complete | Smooth width ease 600ms |

All transitions use `cubic-bezier(0.4, 0, 0.2, 1)` (Material easing).

---

## 10. Dark / Light Theme Spec

| Element | Light | Dark |
|---|---|---|
| Page background | `#f8fafc` | `#0f172a` |
| Card surface | `#ffffff` | `#1e293b` |
| Body text | `#0f172a` | `#f1f5f9` |
| Muted text | `#64748b` | `#94a3b8` |
| Card border | `#e2e8f0` | `#334155` |
| Input bg | `#ffffff` | `#1e293b` |
| Input border | `#cbd5e1` | `#475569` |
| Tab bar border | `#e2e8f0` | `#334155` |
| Sidebar | Always dark (`#0f172a` → `#1e293b`) | Same |
| Accent color | `#10b981` | `#10b981` (same — works on both) |
| Skeleton | `#e2e8f0` → `#f1f5f9` | `#1e293b` → `#334155` |

Default: **dark** (matches sidebar, feels premium).

---

## 11. Accessibility

- All color pairs meet WCAG AA contrast (4.5:1 for body, 3:1 for large text)
- Focus rings: `3px solid var(--color-accent-border)` with `2px offset`
- Interactive elements have `:hover`, `:focus`, and `:active` states
- Error messages always include both color AND an icon (never color-only)
- Audio player uses native `<audio>` controls (full keyboard accessible)
- Skeleton loaders include `aria-label="Loading…"` attribute

---

## 12. Iconography

No icon library dependency. Uses a consistent set of Unicode emoji with defined semantic roles:

| Emoji | Semantic role |
|---|---|
| ⚡ | Brand / generation action |
| ✨ | Creative output (tagline) |
| 📰 | Editorial content (blog) |
| 📲 | Social distribution |
| 🔍 | Critique / analysis |
| 🎙️ | Audio / voiceover |
| 🔄 | Adaptation / refresh |
| 🖼️ | Visual / image |
| 🎬 | Video |
| 📦 | Export / download |
| ✅ | Pass / success |
| ❌ | Fail / error |
| ⚠️ | Warning / degraded |
| 🌙 / ☀️ | Theme toggle |
