# eRx Platform Design System

## Overview

**eRx Platform** is a multi-agent electronic prescription (eRx) processing platform built for healthcare workflows. It uses a Model Context Protocol (MCP) architecture with 9 specialized domain agents orchestrated by a LangGraph StateGraph, all running on MongoDB as the sole persistence layer.

The product is a **dark-mode clinical operations web application** — a dense, data-rich admin interface built for pharmacists, prescribers, and healthcare operations staff. The aesthetic draws from Optum's design token system, applied to a fully dark UI.

---

## Products / Surfaces

| Surface | Description |
|---|---|
| **eRx Dashboard** | Real-time prescription order queue, LangGraph pipeline status, agent activity feed |
| **Agent Monitor** | Health/status of 9 domain MCP servers, live LangGraph workflow viewer |
| **Order Management** | Full prescription order lifecycle: create, track, manage |
| **Domain Views** | Per-domain deep-dives: Patient, Provider, Prescriber, Drug, Sig, Pharmacy, Eligibility, Prior Auth |
| **Log Viewer** | structlog viewer backed by MongoDB `app_logs` collection, 30-day TTL |

---

## Source Materials

- **Codebase (read-only, local mount):** `erx-platform/` — contains architecture docs and UI mockup
  - `erx-platform/erx_ui_mockup.html` — Full 1308-line interactive UI mockup (primary design reference)
  - `erx-platform/eRx_Platform_Architecture_v2.docx` — Architecture v2 (MongoDB + HTMX)
  - `erx-platform/eRx_Platform_Architecture_v3.docx` — Architecture v3 (LangGraph + Zero-Redis)
  - `erx-platform/eRx_Platform_Planning_v3.docx` — Full planning doc for all 9 domain agents
- **Extracted text copies:** `source_docs/*.txt`
- No Figma links were provided.

---

## Technology Stack (for design context)

| Layer | Technology |
|---|---|
| Orchestration | LangGraph StateGraph + Claude Sonnet 4.6 |
| Backend | Python 3.12, FastAPI, FastMCP |
| Data | MongoDB 7, Motor, Beanie ODM |
| UI | HTML5, HTMX 2.0, Alpine.js 3, Jinja2 |
| Typography | Inter (Google Fonts), JetBrains Mono |
| Design Tokens | Optum design tokens (custom properties) |
| Infra | Podman Compose, 13 containers |

---

## CONTENT FUNDAMENTALS

### Tone & Voice
- **Clinical, precise, zero-fluff.** Copy is terse and functional — this is a professional clinical tool, not a consumer app.
- **Technical vocabulary used freely:** NPI, DEA, NDC, MBI, NCPDP, FHIR, PBM, PA, formulary tier — no hand-holding or glossary.
- **Active and assertive.** "Validation failed," not "It looks like there may have been an issue."
- **Abbreviations are standard:** RX, PA, Elig., Sig, p95, TTL, SSE — operators know these.
- **No first/second person in UI labels.** Labels are nouns ("Patient Lookup", "Drug Interactions"), not instructions ("Look up a patient").
- **Timestamps are always precise:** `2026-04-30 09:41:22` — not "2 minutes ago" in logs.
- **Metrics use concise notation:** `1.4s`, `p95 2.1s`, `84ms`, `↑8.3%`.
- **Status copy is unambiguous:** "Dispensed ✓", "PA Required", "Interaction ⚠", "Supervisor Sign-off".
- **No emoji in functional UI.** Unicode geometric symbols (⬡ ◈ ◎ ≡ ⬟ ◆ ◇ ⬢ ≈ ⊕ ◑ ◧ ✓ ⚠ ⟳) used as compact semantic icons.
- **MCP tags use monospace pill style:** `eligibility`, `prior-auth`, `pharmacy` — shown inline as technical provenance labels.

### Casing
- **Section labels:** ALL CAPS, letter-spacing `.08em` (e.g., "MAIN", "DOMAINS", "CLINICAL")
- **Table headers:** ALL CAPS, tight tracking
- **Nav labels:** Title Case
- **Stat labels:** ALL CAPS, small (e.g., "PROCESSED TODAY", "PA PENDING")
- **Button labels:** Title Case (e.g., "+ New eRx", "View All", "Export")
- **Status badges:** Title Case (e.g., "PA Required", "In Fill", "Dispensed ✓")
- **Log messages:** lowercase key=value structured format (`payer=aetna status=covered duration_ms=142`)

### Specific Copy Examples
- Dashboard subtitle: `April 30, 2026 · Real-time eRx processing`
- Agent sub: `MCP · LangGraph · MongoDB`
- Log format: `09:41:22  INFO  eligibility  check payer=aetna status=covered duration_ms=142`
- Pipeline badge: `⟳ PA` (active), `✓ Patient` (done), `Pharmacy` (pending)
- Badge copy: `PA Required`, `Interaction ⚠`, `Verifying`, `Routing`, `Dispensed ✓`

---

## VISUAL FOUNDATIONS

### Colors
Dark-mode-first. Deep navy/slate backgrounds with Optum orange as the primary action/active color.

**Brand / Semantic:**
- `--orange: #FF612B` — primary CTA, active nav, active pipeline step, badge
- `--orange-dk: #E5511F` — hover state for orange
- `--navy: #002677` — Optum brand navy (used sparingly, avatar backgrounds)
- `--blue: #1974D2` — info, links, secondary actions, outline buttons
- `--teal: #007B8A` — MCP server tags, agent icons
- `--green: #00A86B` — success, approved, dispensed, online dots
- `--red: #E53935` — error, interaction alert, denied
- `--amber: #F59E0B` — warning, PA pending, degraded agent
- `--purple: #7C3AED` — rarely used; potential specialty labels

**Surface ramp (dark):**
- `--bg-base: #0C0F1A` — deepest background, body
- `--bg-surface: #141826` — sidebar, topbar
- `--bg-card: #1A2035` — panels/cards
- `--bg-hover: #202840` — hover states
- `--bg-active: #26304D` — selected/active state
- `--bg-border: rgba(255,255,255,.07)` — default borders
- `--bg-border2: rgba(255,255,255,.04)` — inner row dividers

**Text ramp:**
- `--t1: #F1F3FA` — primary text
- `--t2: #8B95B5` — secondary text, table cells
- `--t3: #505878` — muted/disabled text, labels
- `--t4: #2E3452` — ultra-muted, section labels

### Typography
- **Sans:** Inter (Google Fonts) → Optum Sans substitute → system-ui fallback
- **Mono:** JetBrains Mono → Cascadia Code → Courier New
- **Base size:** 13px body, 12px nav, 11px table cells/forms, 10px meta/timestamps, 9–9.5px badges/labels
- **Weights used:** 500 (nav), 600 (buttons, semi-bold UI), 700 (panel titles, stat values, drug names), 800 (stat numbers)
- **Line height:** 1.5 standard, 1.4 dense (log rows), 1.7 code blocks
- **Letter spacing:** `.08em` section labels, `.06em` stat labels, `.05em` table headers, `.02em` MCP tags

### Spacing & Layout
- **Shell:** Sidebar 232px fixed + flexible main column
- **Topbar:** 52px fixed height
- **Content padding:** 18px 20px
- **Gap between sections:** 14px
- **Panel internal padding:** 11–15px
- **Stat cards:** 14px 16px padding

### Corner Radii
- `--r1: 4px` — buttons, filter inputs, log rows, pipeline steps
- `--r2: 8px` — agent cards, KB cards, smaller panels
- `--r3: 12px` — main panels/cards
- `--r4: 16px` — (available, rarely used)
- Badge radius: `10px` (pill-shaped)
- Avatar: `50%` (circle), brand icon: `7px`

### Shadows
- `--sh: 0 1px 3px rgba(0,0,0,.5), 0 4px 20px rgba(0,0,0,.3)` — card elevation
- Focus ring: `0 0 0 2px rgba(255,97,43,.15)` — orange focus glow

### Borders
- Default: `1px solid var(--bg-border)` — `rgba(255,255,255,.07)`
- Hover: `rgba(255,255,255,.12)` (slightly more visible)
- Focused input: `var(--orange)` border + focus ring
- Color-coded: danger cards use `rgba(229,57,53,.3)`, warning `rgba(245,158,11,.3)`, success `rgba(0,168,107,.3)`

### Stat Card Color Accent
Each stat card has a 2px top border in a semantic color (`--orange`, `--blue`, `--green`, `--red`) — no background fill, just the hairline accent.

### Background / Texture
- No images, no gradients, no textures
- Pure dark flat surfaces with border separators
- Glassmorphism not used (clean flat layers)
- Dark-mode color hierarchy through background steps: `base → surface → card → hover → active`

### Animations
- **Transition:** `all .16s cubic-bezier(.4,0,.2,1)` — Material-style ease (standard for hover/active)
- **Pulse:** `pulse 2s ease-in-out infinite` — active agent dots, in-progress pipeline steps
- **Slide-in:** `slidein .22s ease` — new log rows, new activity items appearing
- **Spin:** `spin 1.2s linear infinite` — loading spinner icon
- **No bounces, no spring physics.** Crisp, clinical, predictable.

### Hover / Press States
- **Hover:** background lightens to `--bg-hover` (`#202840`), text lightens to `--t1`
- **Active/selected:** background to `--bg-active` (`#26304D`), text/icon to `--orange`
- **Button hover:** Primary → `--orange-dk`; Ghost → `--bg-active`; Outline → `--blue-lt`
- **No scale transforms** on hover/press — clinical tool, not consumer app

### Cards
- Background: `--bg-card` (`#1A2035`)
- Border: `1px solid var(--bg-border)`
- Radius: `--r3` (12px)
- Shadow: `--sh`
- Panel header: `11px 15px` padding, `1px` bottom border, bold title + optional right actions

### Status Indicators
- Online dot: `7px` circle, colored, with `box-shadow: 0 0 6px currentColor` glow
- Pipeline steps: pill-shaped, flat colored backgrounds per state
- Live badge: green pill — `● LIVE` or `● SSE`

### Imagery
- No photography or illustrations used
- No icons from icon libraries — all geometric Unicode symbols
- Code samples use syntax highlighting (keyword purple, function blue, string green, comment slate)

---

## ICONOGRAPHY

### Approach
eRx Platform uses **Unicode geometric symbols** as icons throughout the UI — no icon font, no SVG sprite, no external library. This is intentional: the UI is served as plain HTML by FastAPI with zero build toolchain.

### Symbol System (Nav & Semantic)
| Symbol | Unicode | Usage |
|---|---|---|
| ⬡ | U+2B21 | eRx brand icon, Dashboard nav |
| ◈ | U+25C8 | Orders, pipeline step icon |
| ◎ | U+25CE | Agent Monitor, agent activity icon |
| ≡ | U+2261 | Log Viewer |
| ◉ | U+25C9 | Patient domain |
| ⬟ | U+2B1F | Provider domain |
| ◆ | U+25C6 | Prescriber domain |
| ◇ | U+25C7 | Order Detail |
| ⬢ | U+2B22 | Drug & Interactions |
| ≈ | U+2248 | Sig Parser |
| ⊕ | U+2295 | Pharmacy |
| ◑ | U+25D1 | Eligibility |
| ◧ | U+25E7 | Prior Auth |
| ✓ | U+2713 | Success / Done / Clear |
| ⚠ | U+26A0 | Warning / Alert |
| ⟳ | U+27F3 | In Progress / Loading |
| ⏸ | U+23F8 | Paused / Human-in-loop |
| ⚙ | U+2699 | Settings |
| ● | U+25CF | Live status dot |

### No Emoji
Emoji are never used in functional UI. Unicode symbols provide the visual language.

### MCP Tags
A distinct pill component styled with `font-family: monospace` in teal: used to label which MCP agent/tool is active for a given order step (e.g., `eligibility`, `prior-auth`, `pharmacy`).

### Status Dots
7px circles with color glow. Green (online), Orange (degraded/warning, pulsing), Red (error), Blue (info).

---

## File Index

```
README.md                       ← This file — design system overview
SKILL.md                        ← Agent skill manifest
colors_and_type.css             ← CSS custom properties: colors, type, spacing, shadows
assets/                         ← Brand assets, logos, icons
  erx_logo_icon.svg             ← eRx hex brand icon (SVG)
source_docs/                    ← Extracted source materials (reference only)
  erx_ui_mockup.html            ← Primary design reference (interactive)
  arch_v2.txt / arch_v3.txt     ← Architecture docs (extracted)
  planning_v3.txt               ← Full planning doc (extracted)
preview/                        ← Design system card previews (registered in Design System tab)
  colors_brand.html
  colors_surface.html
  colors_text.html
  colors_semantic.html
  type_scale.html
  type_mono.html
  spacing_radii.html
  spacing_shadows.html
  components_badges.html
  components_buttons.html
  components_panels.html
  components_tables.html
  components_pipeline.html
  components_forms.html
  components_status_dots.html
  components_mcp_tag.html
ui_kits/
  erx_app/
    README.md                   ← UI kit overview
    index.html                  ← Interactive erx app prototype
    Sidebar.jsx
    Topbar.jsx
    Dashboard.jsx
    AgentMonitor.jsx
    OrdersTable.jsx
    LogViewer.jsx
    PriorAuth.jsx
```
