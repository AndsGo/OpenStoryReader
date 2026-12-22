# OpenStoryReader Design System (`DESIGN.md`)

> A plain-text design system specification (following the `awesome-design-md` convention) for human contributors and AI coding agents working on OpenStoryReader.

## Overview

OpenStoryReader is a **local-first, family picture-book reader and English learning studio**. Its visual language is **"Warm Paper Library"** — calm, tactile, low-glare, and child-friendly without feeling childish or noisy.

- **Aesthetic anchor**: Warm cream storybook paper (`#f5f3e9`) paired with deep forest pine (`#173d31` / `#24624c`) and warm honey-amber highlights (`#fff3c7` / `#ffdf85`).
- **Core UX philosophy**: **The picture book illustration is always the hero.** Controls stay quiet, secondary, and out of the child's sightline.
- **Role separation**: Child-facing reading & learning actions live on the main canvas; parent/library operations (import, export, switch library, device/recording permissions, environment/models) live inside the collapsible `⚙ Manage` menu or book `⋯` menu.
- **Zero-dependency constraint**: No external font CDNs, no external icon libraries, no third-party CSS frameworks. Everything renders offline under a strict Content-Security-Policy (`default-src 'self'`).

---

## Colors (Implemented via CSS Custom Properties in `static/app.css`)

All UI surfaces and controls read from `:root` CSS Custom Properties in [app.css](src/openstoryreader/static/app.css) — never hardcode raw hex values in new rules.

### Light Theme (Warm Paper · Default) & Warm Night Mode (`[data-theme="dark"]`)

| CSS Variable | Light (`:root`) | Night (`[data-theme="dark"]`) | Usage |
|---|---|---|---|
| `--bg-canvas` | `#f5f3e9` | `#141c19` | Page `body` background |
| `--bg-surface` | `#ffffff` | `#1d2924` | Cards, buttons, inputs, dialogs, dropdown panels |
| `--bg-subtle` | `#eff6ef` | `#24342e` | Guide callouts, stat tiles, group bar, word card |
| `--bg-tint` | `#edf3ec` | `#202f29` | Unified playback capsule |
| `--bg-frame` | `#e6e9df` | `#0f1613` | `.sheet` backdrop behind PDF illustrations |
| `--bg-cover` | `#faf9f4` | `#18221e` | Book cover thumbnail letterbox |
| `--bg-header` | `#fbf9f3` | `#18221e` | Top header bar (Warm Paper light surface so the pine-green brand icon pops) |
| `--brand-dark` | `#173d31` | `#0e261e` | Deep brand ink, toast pill |
| `--brand` | `#24624c` | `#2f7d61` | Primary CTA, active tab, progress bar, goal-met day |
| `--ink` / `--ink-strong` | `#25312a` / `#173d31` | `#e8ece6` / `#eef5ef` | Body copy, headings, labels |
| `--ink-muted` | `#476356` | `#a6bab0` | Metadata, counters, captions, sync pill |
| `--border` / `--border-subtle` | `#b7c3b5` / `#d9ddd1` | `#384e45` / `#2b3d36` | Control borders, subtle dividers |
| `--accent-warm` | `#fff3c7` | `#463918` | Active favorite star, warm story reply |
| `--accent-gold` | `#d49819` | `#d49819` | Global `:focus-visible` ring, word hotspot hover |
| `--warn` | `#963910` | `#f0946d` | Validation and sync warnings |
| `--live` | `#a22925` | `#a22925` | Active microphone recording state only |

Night mode is toggled via `#themeToggle` (`🌙` / `☀`) in the header and persisted locally (`openstoryreader.theme`).

---

## Typography

### Font Family

- **UI & Controls**: `system-ui, sans-serif` (native OS sans-serif — crisp CJK + Latin rendering with zero network requests).
- **Story / Dictation Sentence Display**: `Georgia, serif` (`#sceneLine`) to give English story sentences a warm, printed-book feel.

### Hierarchy

| Element | Size | Weight / Line-Height | Notes |
|---|---|---|---|
| App Title (`header h1`) | `clamp(21px, 4vw, 30px)` | Bold | Compact at `20px` on `≤560px` mobile |
| Book / Dialog Heading (`h2`) | `20px–21px` (`19px` mobile) | `600–700` | Always `overflow-wrap: anywhere` for long titles |
| Story Question (`#storyQuestion`) | `clamp(20px, 3vw, 26px)` | `600` / `1.3` | Large, readable for early readers |
| Dictation Word / Input | `22px` (`18px` sentence) | `600` | Centered, `letter-spacing: .06em` for spelling clarity |
| Body & Controls | `16px` (`14px` dense headers/mobile) | `400` / `1.55–1.6` | Default `:root` base `16px` |
| Metadata / Footer (`small`, `.muted`) | `12px–14px` | `400–600` | Used for counters, progress, legal links |

### Principles

- Never load external fonts; respect offline & privacy-first constraints.
- Always pair `overflow-wrap: anywhere; min-width: 0` on titles, book cards, and grid children so long filenames or book IDs never cause horizontal overflow.
- Keep English story text marked with `lang="en"` for accurate screen-reader and browser rendering even when the UI is in Simplified Chinese.

---

## Layout

### Spacing System

- Base rhythm: **4px / 8px / 12px / 16px / 24px**.
- Main container: `max-width: 1200px`, centered, `padding: 26px 18px` desktop (`12px 3vw` tablet/mobile).
- Control rows (`.toolbar`, `.controls`): `gap: 8px–12px`, `flex-wrap: wrap`.
- Card grid (`.shelf`): `grid-template-columns: repeat(auto-fill, minmax(168px, 1fr))`, `gap: 14px` (`2` equal columns, `gap: 10px` on `≤560px`).

### Information Architecture (Strict 2-Tier Rule)

1. **Top Header**: Brand logo + right-aligned compact actions (`Phone & tablet`, `⚙ Manage` dropdown, `Language`). Never scatter admin tools across the header.
2. **Shelf View (2 tiers above covers)**:
   - **Tier 1 (`#learnerBar`)**: Active reader selector + learning assets (`Vocabulary`, `Dictation`, `Stats`, `Parent`) + quiet inline sync pill (`● Synced ↻`).
   - **Tier 2 (`#shelfHeader` + `.toolbar`)**: View tabs (`All / Recent / Favorites`) + group completion readout (`Read 12 / 88`), then filter bar (`Level`, `Search`, `Unread only`) + **single primary CTA (`▶ Play group`)**.
3. **Reader View (Illustration First)**:
   - Minimal top bar (`← Bookshelf`, Title, `☆ Favorite`, `⋯` book menu).
   - Full-width `.sheet` canvas with floating side arrows (`‹` / `›`) on desktop (`≥769px`).
   - Single unified `.playback` capsule bar (`▶ Play narration`, audio scrubber, page counter, auto-turn, speed, loop, restart).
   - Secondary learning strip (`Read aloud`, `Story`, `Tap words`, `Dictation`) + quiet `#groupBar` (`‹ Prev book`, `Book X / N`, `Next book ›`, auto-play limit).

### Whitespace, Immersion & Large-Library Rules

- **True immersive reading**: Entering `#reader` hides the entire `<header>` (`body:has(#reader:not([hidden])) header{display:none}`), freeing ~64px so desktop illustrations reach `min(74vh, calc(100dvh - 235px))` (`~485px` on `1280×720` laptops).
- **Unified Parent Management**: All library & profile administration (`Import`, `Export pack`, `Switch library`, `Manage profiles`, `Devices & recording`, `Environment`) lives inside `⚙ Manage`.
- **Large-Library Progressive Rendering**: `#shelf` renders at most **60 cards per batch** with a `Load more` button (`#loadMore`) so 2,000+ book libraries never freeze low-end tablets; group actions (`Play group`, `Export pack`) still operate on the full filtered list.
- **Transient Feedback (`#toast`)**: Short confirmations (theme switch, pack imported) appear in a bottom-center `#toast` pill (auto-dismiss `2.6s`), keeping `#status` for persistent screen-reader updates.
- **Accessibility**: Global `:focus-visible` (`2px solid var(--accent-gold)`) on all focusable elements, `min-height: 44px` touch targets, and `@media (prefers-reduced-motion: reduce)` honored globally.

---

## Elevation & Depth

- **Flat by default**: Book shelf and toolbars rely on subtle tone shifts (`#f5f3e9` → `#edf3ec` → `#ffffff`) and `1px` borders (`#b7c3b5` / `#d9ddd1`), not heavy drop shadows.
- **Book cards**: Whisper-soft shadow `0 2px 5px #173d3110` for slight paper lift.
- **Floating page arrows**: `0 2px 10px #173d311f` with translucent `#ffffffd9` fill so illustrations remain visible near edges.
- **Dropdown menus (`.menuPanel`)**: Crisp border `#cdd8ce` + `0 10px 28px #102d2724`, `z-index: 30`.
- **Dialogs (`<dialog>`)**: Native top-layer modal with `#102d27a8` backdrop and `border-radius: 18px`.

---

## Shapes

### Border Radius Scale

| Radius | Usage |
|---|---|
| `3px–4px` | Word hotspots, dictation word masks |
| `8px` | Standard buttons, inputs, selects, menu items, thumbnails |
| `10px–12px` | Guide callouts, playback capsule, group bar, `.sheet`, dropdown panels |
| `18px` | Modal dialogs (`<dialog>`) |
| `999px` | Floating desktop prev/next page navigation pills |

### Book Illustrations & Spreads

- Always render book pages and covers with `object-fit: contain` — **never crop** a picture-book illustration.
- Disable accidental image dragging and text selection on `#page` (`user-select: none; -webkit-user-drag: none; touch-action: pan-y pinch-zoom`).

---

## Components

### Buttons (One Primary Action Per Screen)

- **Primary (`.primary`)**: `#24624c` background, `#ffffff` text. **Strict rule**: at most **one** primary button visible per main screen (`▶ Play group` on shelf; `▶ Play narration` in reader; primary confirm CTA inside an open dialog).
- **Secondary (default `button`)**: `#ffffff` background, `#173d31` text, `1px solid #b7c3b5`.
- **Active toggle (`[aria-pressed=true]`)**: `#24624c` fill with white text (tabs, repeat); warm amber `#fff3c7` for favorite star.
- **Disabled**: `opacity: .45; cursor: default`.
- **Minimum touch target**: `min-height: 44px` on all primary/interactive buttons, selects, and search inputs.

### Collapsible Menus (`details.menu`)

- Used for `⚙ Manage` in the header and `⋯` in the reader toolbar.
- Native `<details>/<summary>` (zero JS framework); auto-closes when clicking any menu item or anywhere outside.

### Book Cards (`.book`)

- Vertical card: cover image (`height: 130px` desktop, `112px` mobile, `#faf9f4` backdrop) → compact muted metadata (`small`) → bold book title (`span`) → optional reading progress line (`★ Continue · 2 / 4`).

### Guide & Feedback Banners (`.guide`)

- Soft sage `#edf6ee` rounded container (`12px`) used for step hints, batch import previews, next-book countdowns, and dictation results.

### Dialogs (`<dialog>`)

- Width constrained to `min(520px–960px, 94vw–96vw)` depending on task (narrow for forms/export, wide two-column split for Studio alignment, Story activities, and Scenic Dictation).
- Sticky bottom action row on long forms (`#editor`, `#settings`) so Save/Cancel never scroll out of reach.

---

## Do's and Don'ts

### Do

- Keep **one clear primary green CTA** per view.
- Place every parent/maintenance feature (import, export, environment, library switch, device approval) inside `⚙ Manage` or `⋯`.
- Ensure every new UI string is added to `static/language.js` (`english` map) for full bilingual EN / 简体中文 parity.
- Keep `document.documentElement.scrollWidth <= innerWidth` across all mobile and tablet viewports (`360px` to `1366px`).
- Keep `#listen` visible in the initial viewport on laptop (`1280×720`, `1366×768`) and mobile (`375×667`, `844×390`) screens.

### Don't

- Don't add new full-width status or toolbar rows above the book shelf.
- Don't mark multiple competing buttons as `.primary` on the same screen.
- Don't use harsh saturated red for child learning mistakes (reserve red `#a22925` strictly for live microphone recording).
- Don't add inline `<script>` tags or external CDN links (blocked by strict CSP and violates local-first privacy).
- Don't crop PDF book illustrations with `object-fit: cover`.

---

## Responsive Behavior

### Breakpoints

| Breakpoint | Behavior |
|---|---|
| `≥1025px` & `min-height: 711px` | Full desktop layout; `.sheet img` capped at `min(66vh, calc(100dvh - 350px))` so playback bar stays above the fold |
| `≤1024px` | Reduced header/main padding; flexible search & level inputs; `.sheet img` at `60dvh` |
| `≥769px` | Floating `‹` / `›` page arrows overlaid on left/right sides of `.sheet` |
| `≤768px` | Inline page arrows above `#paper`; touch swipe left/right turns pages |
| `≤560px` | 2-column book grid; stacked reader flex order puts `.playback` above `.sheet` (`order: -1`) so Play is immediately reachable |
| `max-height: 530px` (landscape phone) | Maximizes `.sheet img` to `80dvh` for horizontal spreads |

### Touch Targets

- Every interactive button, select, and search field enforces `min-height: 44px` (WCAG / Apple HIG touch target guideline). Compact utility icons (like `↻` sync or footer `Check updates`) stay outside child reading flows.

---

## Iteration Guide

When adding a new feature to OpenStoryReader:

1. **Classify the user**: Is this a *child reading/learning* action or a *parent/library* action?
   - Parent action → put it inside `⚙ Manage` (shelf) or `⋯` (book), never as a new top-level header button.
   - Child learning action → place it in `#practice` (secondary style) or reuse the existing group queue (`#startGroup` / `#startGroupPractice`).
2. **Check the primary CTA budget**: If the screen already has a `.primary` button, the new button must be secondary.
3. **Reuse existing tokens**: Stick to `#f5f3e9` paper, `#173d31`/`#24624c` pine, `#edf3ec`/`#eff6ef` sage, `#fff3c7` honey, and `#b7c3b5` hairlines.
4. **Verify viewports**: Test both `zh-CN` and `en` on `360×800`, `375×667`, `844×390`, `1280×720`, and `1366×768` before shipping.
