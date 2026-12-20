# Category Presets & Visual Themes

Choose the preset that fits the user's goal, then tailor the script and visuals. Always keep reading text `>= 28px`, WCAG AA contrast (`>= 4.5:1`), and clean margins (`>= 72px` horizontal, bottom `y <= 1520` on `1080×1920` Reels or `y <= 760` on `1920×1080` YouTube).

## 1. Educational & Technical Explainer (Dark Studio)
- **Best for:** Explaining algorithms, architectures (CNN, DNS, HTTPS), finance concepts, science topics.
- **Palette:** Background `#0B0E14`, Card `#0F172A`, Border `#334155`, Text `#F8FAFC`, Muted `#94A3B8`, Accents `#38BDF8` (cyan), `#818CF8` (indigo), `#F59E0B` (amber), `#34D399` (emerald).
- **Fonts:** `Inter` (headings/UI), `JetBrains Mono` (stage badges, metrics, code/math tags).
- **Pacing & Structure:**
  - `0–5s`: Strong question/problem hook + 4-stage roadmap pill list.
  - Middle beats: One concept per scene (Input grid → animated process/filter → compression/reduction → output prediction).
  - Closing: Real-world applications (3 icon cards).
- **Recommended Captions:** `--max-chars 26` (`9:16`) or `42` (`16:9`).

## 2. Product Marketing & SaaS Demo (High-Contrast Modern)
- **Best for:** App launches, SaaS feature spotlights, coffee/ecommerce promos, landing page teasers.
- **Palette:** Background `#111827`, Card `#1F2937`, Primary Accent `#F59E0B` (or `#22C55E` / brand color), Text `#F9FAFB`, Highlight Pill `#3B82F6`.
- **Fonts:** `Montserrat` / `Inter` (bold uppercase hooks), `JetBrains Mono` (price/metric tags).
- **Pacing & Structure:**
  - `0–3s`: Pain point or bold outcome (`"STOP WASTING 5 HOURS EDITING"`).
  - `3–15s`: 3-step solution cards or framed screen recording (`screen` shot with glowing `mark` callout).
  - `15–25s`: Social proof / before-after `split` / `bars2` metric comparison.
  - `25–30s`: Clear CTA card (`"TRY IT FREE TODAY"`).

## 3. Talking-Head & Faceless Reels / YouTube (`ytb-edit-kit`)
- **Best for:** Creator voiceovers, camera talking-head videos trimmed for retention, tutorial walkthroughs.
- **Workflow:**
  - If raw camera `.mp4` provided: run `prep-audio` → `apply-cuts-to-video` to remove dead air from both video and audio, then mix camera clips (`full` / `screen`) with `ytb-edit-kit` kinds (`words`, `cards`, `flow`, `compare`, `receipt`) from `tools/edit_kit/KINDS.md`.
  - If voice-only: use `ytb-edit-kit` `shots.py` + `build.py` + `storyboard.py` directly (note `KINDS.md` templates target `16:9` by default; build custom HyperFrames HTML scenes when targeting `9:16`).
