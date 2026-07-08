# Requirements Specification — AI Content Engine Pro UI
**Version 1.0 · July 2026**

---

## 1. Overview

This document defines the functional requirements (what the UI must do), non-functional requirements (how well it must do it), and user stories for the Content Engine Pro UI refactor. The scope is limited to the Streamlit frontend (`app.py` + injected CSS/JS). No changes to backend pipeline modules (`text_gen.py`, `critique.py`, etc.) are required.

---

## 2. User Personas

| Persona | Description | Primary Goal |
|---|---|---|
| **Maya** — Growth Marketer | Non-technical; runs campaigns for 3-5 products/week | Generate a complete, polished campaign in under 2 minutes |
| **Dev** — AI Engineer (builder/tester) | Technical; evaluating the engine output quality | Inspect critique verdicts, retry logic, and raw JSON output |
| **Alex** — Brand Manager | Visual-first; cares about tone and channel fit | Adapt the same campaign for multiple channels without re-generating |

---

## 3. Functional Requirements

### FR-1 · Theme Switcher

| ID | Requirement | Priority |
|---|---|---|
| FR-1.1 | The app shall provide a Light / Dark theme toggle accessible from the sidebar | Must |
| FR-1.2 | The selected theme shall persist across page interactions using `localStorage` | Should |
| FR-1.3 | The default theme shall be Dark | Must |
| FR-1.4 | Theme transition shall be smooth (CSS transition, no flash) | Should |

### FR-2 · Input & Validation

| ID | Requirement | Priority |
|---|---|---|
| FR-2.1 | The sidebar shall contain labeled inputs for Product Name, Target Audience, and a Brand Tone selectbox | Must |
| FR-2.2 | Clicking Generate with empty Product Name shall display an inline error and halt execution | Must |
| FR-2.3 | Clicking Generate with empty Target Audience shall display an inline error and halt execution | Must |
| FR-2.4 | Single-character inputs shall be rejected with a descriptive error message | Must |
| FR-2.5 | All-digit inputs (e.g., "12345") shall be rejected with a descriptive error message | Must |
| FR-2.6 | Inputs shall be trimmed of leading/trailing whitespace before validation | Must |
| FR-2.7 | Input fields shall show a visible focus ring matching the accent color | Should |

### FR-3 · Hero / Landing State

| ID | Requirement | Priority |
|---|---|---|
| FR-3.1 | Before generation, the main area shall show a hero section with headline, subtitle, and a feature mini-grid | Must |
| FR-3.2 | The hero shall include a Call-to-Action that visually directs the user to the sidebar | Must |
| FR-3.3 | The hero section shall include a 3-column feature grid describing Self-Critique, Voiceover, and Channel Adaptation | Should |
| FR-3.4 | The hero background shall include a subtle radial glow behind the headline | Should |

### FR-4 · Progress Feedback

| ID | Requirement | Priority |
|---|---|---|
| FR-4.1 | A progress bar shall be visible for the entire generation pipeline | Must |
| FR-4.2 | Each pipeline stage shall update the bar with a descriptive text label | Must |
| FR-4.3 | The progress bar shall use the accent color gradient styling | Should |
| FR-4.4 | Content cards shall display as skeleton loaders while generation is in progress | Should |

### FR-5 · Self-Critique Panel

| ID | Requirement | Priority |
|---|---|---|
| FR-5.1 | After generation, a collapsible "Self-Critique Report" panel shall appear at the top of the Text Assets tab | Must |
| FR-5.2 | The panel shall display a pass/fail verdict for each asset (tagline, blog, social) | Must |
| FR-5.3 | Pass verdicts shall be displayed in green with a ✅ icon | Must |
| FR-5.4 | Fail verdicts shall be displayed in red with a ❌ icon and the critic's issue text | Must |
| FR-5.5 | If an asset fails after all retries, a visible yellow ⚠️ warning flag shall appear above that asset | Must |
| FR-5.6 | The critique panel shall auto-expand if any warning is present; collapsed by default on full pass | Must |

### FR-6 · Text Asset Display

| ID | Requirement | Priority |
|---|---|---|
| FR-6.1 | The Tagline shall be displayed in a dedicated card at display font size in the accent color | Must |
| FR-6.2 | The Blog Introduction shall be displayed in a card with comfortable line-height and readable body size | Must |
| FR-6.3 | Social posts shall be shown in sub-tabs (Twitter, Instagram, LinkedIn) with character count badges | Must |
| FR-6.4 | A "Copy all text as plain text" expander shall dump all text assets | Should |

### FR-7 · Voiceover Panel

| ID | Requirement | Priority |
|---|---|---|
| FR-7.1 | After generation, a Voiceover section shall appear below the Blog card | Must |
| FR-7.2 | If audio synthesis succeeded, a playable audio widget shall be shown (Streamlit `st.audio`) | Must |
| FR-7.3 | A download button for the MP3 file shall be shown alongside the player | Must |
| FR-7.4 | The audio provider name shall appear as a monospace badge | Should |
| FR-7.5 | If audio fails but script succeeded, the script text shall be displayed as a fallback | Must |
| FR-7.6 | If both audio and script fail, a concise warning message shall be shown | Must |
| FR-7.7 | The voiceover script shall be viewable in a collapsible expander below the player | Should |

### FR-8 · Multi-Channel Adaptation

| ID | Requirement | Priority |
|---|---|---|
| FR-8.1 | A dropdown selector with "B2B LinkedIn", "Gen-Z TikTok", "Parents Facebook" shall appear below the social posts | Must |
| FR-8.2 | An "🔄 Adapt" button shall trigger adaptation on click | Must |
| FR-8.3 | Adaptation shall rewrite tagline, blog, and social posts only — hero image and video shall NOT be re-generated | Must |
| FR-8.4 | Adapted content shall render immediately below the selector in the same card style | Must |
| FR-8.5 | A caption shall explicitly state "🖼️ Image and video assets are unchanged" | Must |
| FR-8.6 | Adaptation results shall be persisted in `st.session_state` for the session duration | Should |
| FR-8.7 | Adaptation failure shall display an inline error message, not crash the app | Must |

### FR-9 · Visual Assets Tab

| ID | Requirement | Priority |
|---|---|---|
| FR-9.1 | The Visual Assets tab shall show Hero Image and Promotional Video in a 2-column layout | Must |
| FR-9.2 | MP4 videos shall render with Streamlit's native `st.video()` player | Must |
| FR-9.3 | GIF animations shall render with `st.image()` | Must |
| FR-9.4 | Download buttons shall be available for both image and video | Must |
| FR-9.5 | A provider badge (e.g., "🎬 MP4 — fal.ai") shall label the video asset | Should |

### FR-10 · Export

| ID | Requirement | Priority |
|---|---|---|
| FR-10.1 | A Campaign JSON download button shall export all text assets | Must |
| FR-10.2 | A ZIP bundle download shall package text JSON + image + video | Must |
| FR-10.3 | Export buttons shall be visible below the tabs at all times after generation | Must |

---

## 4. Non-Functional Requirements

### NFR-1 · Responsiveness

| ID | Requirement |
|---|---|
| NFR-1.1 | Layout shall be fully usable on viewports from 375px (iPhone SE) to 1920px (wide desktop) |
| NFR-1.2 | The feature mini-grid shall collapse from 3-col → 2-col → 1-col as viewport narrows |
| NFR-1.3 | Card padding shall reduce on small viewports to prevent overflow |
| NFR-1.4 | Font sizes shall use `clamp()` for fluid scaling between breakpoints where possible |

### NFR-2 · Performance

| ID | Requirement |
|---|---|
| NFR-2.1 | The CSS injection block shall complete in < 50ms (it is static HTML, no layout shift) |
| NFR-2.2 | No blocking external JS calls — all CDN resources are fonts only (async) |
| NFR-2.3 | Theme toggle shall not cause a full page reload |

### NFR-3 · Accessibility

| ID | Requirement |
|---|---|
| NFR-3.1 | All color combinations shall meet WCAG AA (4.5:1 body text, 3:1 large text) |
| NFR-3.2 | Interactive elements shall have visible `:focus` styles |
| NFR-3.3 | Error messages shall use both color AND an icon — never color alone |
| NFR-3.4 | The audio player shall use native browser controls (keyboard accessible) |

### NFR-4 · Reliability

| ID | Requirement |
|---|---|
| NFR-4.1 | Any single pipeline failure (text, image, video, voice, critique) shall not crash the app |
| NFR-4.2 | All failures shall render a styled error component, not a Python traceback |
| NFR-4.3 | Invalid inputs shall be caught before any API call is made |

### NFR-5 · Maintainability

| ID | Requirement |
|---|---|
| NFR-5.1 | All CSS custom properties shall be defined in a single `:root` block at the top of the style injection |
| NFR-5.2 | Each major UI section shall be clearly commented with `# ── SECTION NAME ──` banners |
| NFR-5.3 | Theme variables shall be the only values that change between light/dark mode — no duplicate rules |

---

## 5. User Stories

### Epic 1 — First-Time Use

```
US-01  As Maya, I want to see a compelling hero section when I open the app
       so that I immediately understand what the tool does.

US-02  As Maya, I want clear input labels and placeholders in the sidebar
       so that I know exactly what to type without reading docs.

US-03  As Maya, I want immediate feedback if I leave a field empty
       so that I don't waste time waiting for an API call to fail.
```

### Epic 2 — Generation Flow

```
US-04  As Maya, I want a progress bar with step labels while content generates
       so that I know the app is working and roughly how long to wait.

US-05  As Dev, I want to see skeleton loaders in place of content cards
       while generation runs, so the layout doesn't jump when content appears.

US-06  As Maya, I want the finished tagline to be visually prominent
       so that the campaign's core message is the first thing I read.
```

### Epic 3 — Quality & Critique

```
US-07  As Maya, I want the app to automatically fix weak copy before showing it
       so that I always see the best possible output, not just the first draft.

US-08  As Dev, I want a Self-Critique Report panel that shows me exactly what
       the AI critic said about each asset, so I can evaluate output quality.

US-09  As Maya, I want a clear yellow warning flag if an asset couldn't be fixed
       after retries, so I know to manually adjust it.
```

### Epic 4 — Audio

```
US-10  As Alex, I want a playable audio widget on the results page
       so I can listen to the voiceover without downloading anything.

US-11  As Alex, I want to download the voiceover as an MP3
       so I can use it in a video editor or presentation.

US-12  As Dev, I want to see the adapted voiceover script in an expander
       so I can compare it against the original blog text.
```

### Epic 5 — Multi-Channel

```
US-13  As Alex, I want a dropdown to select a target channel and an Adapt button
       so I can instantly preview how the same campaign reads on TikTok vs LinkedIn.

US-14  As Alex, I want the hero image and video to stay unchanged during adaptation
       so I don't have to wait for expensive re-generation just to see copy changes.

US-15  As Maya, I want adapted content to appear in the same card layout as
       the originals, so it's easy to compare them side-by-side.
```

### Epic 6 — Visual Polish

```
US-16  As Maya, I want a dark/light theme toggle
       so I can use the app comfortably in bright or dim environments.

US-17  As Dev, I want hover states and focus rings on all interactive elements
       so the app feels production-quality and not prototype-level.

US-18  As Maya, I want the export buttons to always be visible below the tabs
       so I don't have to hunt for the download options.
```

---

## 6. Out of Scope

The following are explicitly out of scope for this UI refactor:

- Changes to `text_gen.py`, `critique.py`, `voiceover.py`, `adapt.py`, `image_gen.py`, `video_gen.py`
- A separate landing page or marketing site (this is an app, not a website)
- User authentication or session persistence across browser refreshes
- Real-time streaming of LLM output (Streamlit does not support SSE natively)
- A mobile hamburger menu (Streamlit's sidebar handles responsive collapse natively)

---

## 7. Constraints

| Constraint | Impact |
|---|---|
| Streamlit 1.35 | No React components, no direct DOM access; styling via CSS injection only |
| No new Python packages for UI | `fal-client` is the only new dep; no `streamlit-extras` or similar |
| Single-file UI (`app.py`) | All CSS/JS must be injected inline; no external `.css` files |
| Streamlit sidebar is always rendered | "Mobile hamburger" is handled by Streamlit's own responsive sidebar behavior |
