# AGENT.md — Project Context & AI Developer Guide

## 1. Project Overview
This project creates a **3D ASCII Flower Bouquet Gift Experience** that runs both in true-color terminals (via Python) and as a self-contained static web page (`web/index.html` & `docs/index.html`).

It is a hybrid inspired by two reference projects located in `./inspiration/` (which must remain untouched as read-only reference material):
1. **`./inspiration/ascii-flower-bouquet/`** — Provides the high-density 3D procedural point-cloud engine (~195k sampled 3D points in Python/NumPy), simultaneous 3D bud-unfolding bloom animation (16s), Z-buffer rasterization with silhouette edge darkening, swirling 3D world-space falling petals, pure black minimalist web layout, SoundCloud background music integration, and the glowing `"Open"` gate screen.
2. **`./inspiration/ascii-bouquet/`** — Provides the macOS-style terminal window header with colored traffic-light dots (`#ff5f57`, `#febc2e`, `#28c840`), customizable window title (`~/for-you`), and the italic serif (`Instrument Serif`) **typewriter message with a blinking caret** positioned directly underneath the bouquet canvas inside the terminal window frame.

---

## 2. Core Functional & Visual Requirements

### A. 3D Procedural Flowers (`flowers.py`)
- **Primary Flowers:** **Gerberas** (`gerbera`) and **Tulips** (`tulip`) only for the main flower heads (replacing the roses, daisies, sunflowers, asters, and cosmos from the original reference).
  - **Gerbera (`gerbera`):**
    - Large Fibonacci-spiral (phyllotaxis) domed disc center with a two-tone eye (dark bronze/chocolate core + warm golden-amber outer ring) and short inner trans-florets.
    - 2 to 3 staggered concentric rings of long, strap-shaped ray petals (`~22–26` petals per ring) that cup gently and arch at the tips.
  - **Tulip (`tulip`):**
    - 6 broad, cupped tepals arranged in 2 interlocking rings of 3 (3 inner tepals + 3 outer tepals offset by 60°) forming an egg/goblet-shaped 3D cup.
    - Seam shading where outer tepals overlap inner tepals, plus a golden-yellow stamen/pistil center inside the cup.
- **Fillers & Structure:**
  - Keep **Lavender spikes** (`lavender`) and **Baby's Breath sprigs** (`sprig`) tucked into the gaps between the Gerbera and Tulip heads.
  - Keep the **40-leaf green skirt** (`leaf`), **quadratic Bézier stems** (`stem`), and **spiraled ribbon with knot and trailing tails** (`ribbon`).

### B. Vivid Same-Family Color Palette (`bouquet.py` & `petals.py`)
- Both Gerberas and Tulips must use a **vivid mix** built from the same five
  color families, with high chroma and a deep saturated inner tone so nothing
  fades to grey against the black background:
  - **Blush Pink**
  - **Peach / Coral**
  - **Creamy White**
  - **Butter Yellow**
  - **Lilac / Lavender**
- The 19 main flower heads sit on a gently domed cap, alternating species (Gerberas & Tulips) and distributed so no two adjacent neighbors share the same color family, crowned by a focal Gerbera at the center.
- The ribbon and drifting 3D falling petals (`petals.py`) must also use matching vivid tones.

### C. 3D Rendering & Bloom Animation (`renderer.py`)
- **Simultaneous 3D Bloom:** Every flower head starts as a closed bud and unfolds outward over 16 seconds (`BLOOM_TIME = 16.0`), then maintains a subtle loopable breathing motion.
- **Shading & Outlines:** Two-sided Lambertian diffuse + Blinn-Phong specular + depth cueing + Z-buffer silhouette edge darkening (comparing neighbor depths so overlapping flower heads have crisp shadow outlines) + dynamic brightness glyph ramp (`.:+*o%@`).

### D. Web Experience (`web/template.html` & `export_web.py`)
- **Single Gift Page:** A clean, distraction-free gift page on a pure black (`#000000`) background.
- **Window Header (from Image 1):** Colored macOS traffic-light dots (red, yellow, green) + customizable header title (e.g., `~/for-you`).
- **Typewriter Message Underneath (from Image 1):**
  - Placed inside the bottom of the terminal window frame directly beneath the `<canvas>`.
  - Uses italic `Instrument Serif` typography.
  - Types out character-by-character with a blinking pink caret as the bouquet blooms, with optional `For [To]` and `— [From]` lines.
  - Supports URL query parameter overrides (`?msg=...&to=...&from=...&title=...`) in addition to baked-in defaults from `export_web.py`.
- **Opening Gate & Music (from Image 2):**
  - Starts with a beating heart / glowing `"Open"` button (`#gate`) when browser autoplay is blocked.
  - Tapping `"Open"` starts the SoundCloud background music, the 18s 3D bloom intro, and the typewriter message simultaneously.
  - Clicking `"Replay bloom"` below the window resets both the 3D bloom animation and the typewriter effect together.

---

## 3. Staged Development & Git Workflow
All development must be executed in **5 distinct, modular stages**, with each stage verified and committed separately to Git before moving to the next:

1. **Stage 1 — Core 3D Engine & Modular Base Setup:**
   - Set up `renderer.py`, `main.py`, `requirements.txt`, `.gitignore`, and base math/container structures in `flowers.py`.
   - Commit: `feat(core): set up 3D point-cloud renderer and base geometry modules`
2. **Stage 2 — 3D Procedural Gerbera & Tulip Generators:**
   - Implement `gerbera(...)` and `tulip(...)` alongside `lavender`, `sprig`, `leaf`, `stem`, `ribbon`, and `petal_template` in `flowers.py`.
   - Commit: `feat(flowers): implement procedural 3D Gerbera and Tulip geometry`
3. **Stage 3 — Soft Pastel Bouquet Arrangement & Pastel Falling Petals:**
   - Implement the pastel Gerbera + Tulip arrangement in `bouquet.py` and pastel 3D falling petals in `petals.py`.
   - Commit: `feat(bouquet): arrange pastel Gerbera and Tulip bouquet with 3D drifting petals`
4. **Stage 4 — Web UI Template (macOS Window Bar + Typewriter Serif Message + Music Gate):**
   - Create `web/template.html` and `web/favicon.ico` integrating the macOS dots, canvas player, typewriter message underneath, replay sync, and SoundCloud gate.
   - Commit: `feat(web): build minimalist terminal UI with macOS header and typewriter message`
5. **Stage 5 — Web Exporter CLI & Pre-rendered Production Build:**
   - Create `export_web.py` with CLI flags (`--message`, `--to`, `--from`, `--title`, `--out`), generate `web/index.html` and `docs/index.html`, and write `README.md`.
   - Commit: `build(web): add configurable web exporter and generate static production bundle`

---

## 4. Rules for AI Agents Working on This Repo
- **Never modify or delete `./inspiration/`**: Treat `./inspiration/` as read-only reference material; do not commit `./inspiration/` if it is untracked or keep it ignored in `.gitignore`.
- **Follow the Staged Commit Plan**: Do not lump multiple stages into a single commit. Verify each stage works before committing.
- **Maintain High 3D Visual Quality**: Ensure point density, surface normals, and bloom axis decompositions (`bid`, `bloom_c`, `bloom_a`) are properly populated on every Gerbera and Tulip head so lighting, Z-buffer outlines, and bud unfolding look natural from all 360° angles.
