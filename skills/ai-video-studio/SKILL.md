---
name: ai-video-studio
description: >-
  Use when a user wants to create, script, narrate, caption, or render an
  educational explainer, product marketing video, talking-head edit, or
  vertical Reel/YouTube video from a topic, script, voice clip, or camera
  recording without paid video credits.
---

# AI Video Studio

## Overview

End-to-end production pipeline that turns a plain-English idea, voice recording, or talking-head video into a verified, captioned MP4 (`16:9` or `9:16`) using `ytb-edit-kit`, `HyperFrames`, `FFmpeg`, free neural TTS (`edge-tts`), and optional free Google Colab T4 voice cloning (`ChatterboxTTS`).

**Core Capability Boundary (Check BEFORE Preflight):**
- **What this skill builds:** 2D code-driven motion graphics, technical/educational diagrams, charts, SaaS/UI product promos, word-synced captions, and trimmed talking-head/screen-recording edits.
- **What this skill does NOT build:** Photorealistic AI avatars or 3D/AI character motion transfer from a selfie video. If the user asks to turn themselves into a 3D/Pixar/AI character, stop **before** running `preflight` or `bootstrap`, explain this gap upfront, and route to `kling-ai` (if they have credits) or external GPU/Colab models (`LivePortrait`, `EchoMimicV2`, `Wan2.2`).

## Dependencies

Reuse existing installed skills rather than reimplementing their domains:
- **`uv`:** Verify `uv` is installed and on `PATH` before invoking `video_studio_cli.py`.
- **`ytb-edit-kit` workspace skills (`about-me`, `design-system`, `script-and-audio`, `edit`):** Use when customizing creator brand colors/fonts (`brand/design.json`) or assembling template shots from `tools/edit_kit/KINDS.md`.
- **`modern-web-guidance`:** Apply clean modern HTML/CSS/SVG practices when building custom `HyperFrames` scenes.
- **`verification-before-completion`:** Require passing `hyperframes check`, storyboard inspection, and `final-check` before declaring any video finished.

## Quick Start

Resolve `<SKILL_DIR>` as the directory containing this `SKILL.md` (and `<PLUGIN_ROOT>` as `<SKILL_DIR>/../..`), then invoke the bundled CLI through `uv run` (never bare script paths):

```powershell
uv run "<SKILL_DIR>/scripts/video_studio_cli.py" preflight --output preflight.json
```

Read `preflight.json` (`ytb_edit_kit.root` holds the resolved kit path). If `ready` is `false`, ask the user once for permission and run `bootstrap`:

```powershell
uv run "<SKILL_DIR>/scripts/video_studio_cli.py" bootstrap --workspace "<WORKSPACE>" --install-missing yes --output bootstrap.json
```

If the user has no active workspace, default `<WORKSPACE>` to `~/Antigravity-Video-Editor`.

## Utility Scripts

Every subcommand in `<SKILL_DIR>/scripts/video_studio_cli.py` requires `--output <json>` and writes structured JSON to disk:

| Subcommand | When to Run | Key Flags |
| :--- | :--- | :--- |
| `preflight` | First on every in-scope video request | `[--kit-root <dir>] --output <json>` |
| `bootstrap` | When `preflight.json` shows `ready: false` | `--workspace <dir> --install-missing <yes\|no> --output <json>` |
| `prep-voice-sample` | Extract clean 11s `ref_clean.wav` (auto-skips leading silence) | `--input <file> [--start auto\|<sec>] [--duration 11] --output-wav <wav> --output <json>` |
| `enhance-voice` | Locally denoise, warm EQ, and normalize user speech (`-14 LUFS`) | `--input <file> [--strength studio\|light] --output-wav <wav> --output <json>` |
| `colab-snippet` | Format `script.txt` into a copy-paste block for Colab Cell 3 | `--script-file <txt> [--out-name cloned_voice.wav] --output <json>` |
| `tts-instant` | User wants free instant narration without recording | `--script-file <txt> --voice en-US-AndrewNeural --rate "+0%" --fallback-offline yes --output-mp3 <mp3> --output <json>` |
| `prep-audio` | Convert voice/video to `voice_tight.wav` + `words_tight.json` + `cuts.json` | `--input <file> --script-file <txt> --video-dir <dir> --kit-root <dir> --output <json>` |
| `scaffold-project` | Create `project/` with fonts, `voice_tight.wav`, `index.html`, and `part1.html` | `--video-dir <dir> --kit-root <dir> --format <16:9\|9:16> --duration <sec> --bg <hex> --output <json>` |
| `captions` | Generate `.srt`/`.ass` with single or multi-word keyword highlights | `--words-json <json> --format <16:9\|9:16> --max-chars <26\|42> --keywords <csv> --out-prefix <path> --kit-root <dir> --output <json>` |
| `burn-captions` | Burn an existing `.ass` file onto a rendered MP4 | `--ass-file <ass> --input-mp4 <mp4> --output-mp4 <mp4> --output <json>` |
| `apply-cuts-to-video` | User provided a talking-head `.mp4` to silence-trim | `--raw-video <mp4> --cuts-json <json> --output-mp4 <mp4> --output <json>` |
| `final-check` | Verify rendered MP4 word clarity and `-14 LUFS` loudness | `--video-dir <dir> --render-mp4 <mp4> --kit-root <dir> --output <json>` |

## Workflow

Execute Stages 1–7 in order after confirming the request is in scope.

### 1. Preflight & Honest Intake
1. Run `preflight` and inspect `preflight.json`. Note `memory_gb.low_memory_mode` (`true` when RAM <= 8.5 GB) and `tools.npx.use_cmd_on_windows`.
2. If `ready` is `false`, ask permission once and run `bootstrap --install-missing yes`.
3. Ask non-technical users up to 3 concise plain-English questions (skip any already answered):
   - **Setup (if missing):** Category (Educational explainer, Product/SaaS promo, or Talking-head/Screen tutorial per [category-presets.md](references/category-presets.md)), Format (`9:16` Reel `1080×1920` or `16:9` YouTube `1920×1080`), and Voice Mode (Instant free narrator, Colab voice clone, or User recording).
   - **Content (if missing for promos/explainers):** Brand/product name, key offer/call-to-action, or specific points to highlight—never invent brand pricing/URLs silently; mark any proposed placeholder copy clearly in Stage 2.

### 2. Script Preparation
- Write short, breathable sentences (65–85 words for ~30s; 100–130 words for ~45–50s).
- Open with a strong hook in the first 3–5 seconds; avoid AI clichés (*"In today's world"*, *"game-changer"*, *"dive in"*).
- Confirm proposed script copy with the user if key brand details were missing, and save to `videos/<name>/script.txt`.

### 3. Voice Generation or Enhancement
- **Mode A (Instant Studio Narrator):** Choose an appropriate voice (e.g., `en-US-AndrewNeural`, `en-US-AriaNeural`, `en-IN-PrabhatNeural`, `en-IN-NeerjaNeural`) and run `tts-instant`.
- **Mode B1 (Colab Voice Cloning via `ChatterboxTTS` + Google Drive Persistence):**
  1. If the user supplied an audio/video clip for cloning, run `prep-voice-sample --start auto` to create a clean 24 kHz mono `ref_clean.wav` (Step 2 in Colab also auto-normalizes raw uploads if needed).
  2. Open `https://colab.research.google.com/github/vyas-1234/ai-video-studio/blob/main/assets/voice_clone_colab.ipynb` (or local `<PLUGIN_ROOT>/assets/voice_clone_colab.ipynb`) in Google Colab (`Runtime -> Change runtime type -> T4 GPU`). Step 2 saves/loads `MyDrive/ai-video-studio/ref_clean.wav` automatically (migrating `MyDrive/ytb-edit-kit/ref_clean.wav` if present); only on first-ever setup ask the user to click **Choose Files** once.
  3. Run `colab-snippet` on `script.txt` and pass `form_script_text` into **Step 3A** (`SCRIPT` form field in Colab), run it, and save the downloaded `.wav` into `videos/<name>/audio/`.
- **Mode B2 (Colab Voice Upgrade / Speech-to-Speech via `ChatterboxVC`):**
  - If the user recorded the full speech themselves and wants AI voice smoothing/conversion (preserving their exact pacing & emotion while polishing tone against their clean Drive reference), instruct them to run **Step 3B** in the Colab notebook and pass the downloaded `upgraded_voice.wav` to Stage 4.
- **Mode C (User Recording / Talking-Head Video):** Optionally run `enhance-voice --strength studio` locally to denoise, warm EQ, and level their audio before passing it (or their raw talking-head `.mp4`) to Stage 4.

### 4. Word Timings, Silence Cuts & Captions
1. Run `prep-audio` (always pass `--script-file` so Whisper spells domain terms and names accurately).
2. Read `prep_audio.json` and `words_tight.json`. If `whisper_warnings` reports a `> 4s` skipped span, slice that range with `ffmpeg` and re-transcribe per [troubleshooting.md](references/troubleshooting.md).
3. If the user supplied a talking-head `.mp4` and wants their camera footage trimmed to match the tightened voiceover, run `apply-cuts-to-video` using `cuts.json`.
4. Run `captions` (`--format 9:16 --max-chars 26` or `--format 16:9 --max-chars 42`, passing 3–6 key words/phrases in `--keywords`).

### 5. Scene Authoring & Mandatory Storyboard Gate
1. For standard `16:9` template beats (`KINDS.md`), author `videos/<name>/shots.py`, run `build.py`, and generate `videos/<name>/storyboard/storyboard.jpg` via `storyboard.py`.
2. For `9:16` Reels or custom domain diagrams (CNN, DNS, SaaS UIs), run `scaffold-project` first, then author HTML/CSS/SVG/GSAP scenes in `videos/<name>/project/compositions/part1.html` following [hyperframes-patterns.md](references/hyperframes-patterns.md):
   - `>= 28px` reading font floor, `>= 4.5:1` contrast, zero overlapping text, deterministic GSAP tweens only (no `tl.add(fn)` DOM mutations), `>= 2.0s` hold on the final closing line.
   - Sync every animation onset to exact timestamps in `words_tight.json`.
3. From `videos/<name>/project`, capture snapshots across every scene (`npx.cmd --yes hyperframes@0.8.226 snapshot . --at <timestamps> --no-end -o ..\storyboard\frames`) and inspect `videos/<name>/storyboard/frames/contact-sheet.jpg` (or `storyboard.jpg`) via `read_file`.
4. **Wait for user `"go"`** before rendering the full MP4 (unless the user explicitly requested straight-through auto rendering).

### 6. Quality Check, Render & Audio Verification
From `videos/<name>/project`:
1. Run `npx.cmd --yes hyperframes@0.8.226 check` and fix any layout, overlap, contrast, or runtime errors before rendering.
2. Render with bumped version numbers (`_v01.mp4`, `_v02.mp4` — never overwrite):
   ```powershell
   npx.cmd --yes hyperframes@0.8.226 render . -o ..\renders\<name>_v01.mp4
   ```
   *(If `low_memory_mode` is `true`, advise closing heavy apps before rendering long timelines.)*
3. Run `final-check` on the rendered MP4, then burn the `.ass` subtitles using `burn-captions` (`_v01_captioned.mp4`).

### 7. Handoff
Deliver clickable `file://` links to the clean MP4, captioned MP4, `.srt`/`.ass` captions, and storyboard contact sheet, along with observed duration, file size, and check results.

## Rate Limiting

`tts-instant` enforces a cross-process file-lock rate limiter (`FileRateLimiter` in `scripts/video_studio_cli.py`, minimum `1.0s` interval via `time.monotonic()`) with exponential backoff retries (`1s`, `2s`) logged to `stderr`. On HTTP `429` throttling, it raises `RateLimitError` (or falls back to offline OS TTS when `--fallback-offline yes`).

## Common Mistakes

| Mistake | Correct Action |
| :--- | :--- |
| Running `npx` in Windows PowerShell | Use `npx.cmd` so PowerShell ExecutionPolicy does not block `npx.ps1`. |
| Using `tl.add(() => ...)` for stage text/colors | Tween CSS/SVG properties directly on GSAP timeline for deterministic seeking. |
| Sliding labeled filters over numbered pixel grids | Remove tiny text from pixel tiles (use color shading) or mark decorative layers `data-layout-ignore`. |
| Using `Node.js < 22` with HyperFrames | Upgrade to Node `>= 22` via `bootstrap --install-missing yes`. |
| Accepting AI character/Pixar requests under this skill | Stop before `preflight`; explain `ai-video-studio` builds 2D motion graphics/edits, not 3D/AI avatars. |
