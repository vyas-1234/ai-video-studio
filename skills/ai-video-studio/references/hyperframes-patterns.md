# HyperFrames Composition & Quality Patterns

Follow every rule below so `hyperframes check` passes with **0 errors** and renders cleanly even on 8 GB RAM laptops.

## 1. Deterministic GSAP Rules
- **NEVER use `tl.add(() => { dom.textContent = ... })` for visual state changes.** HyperFrames renders and snapshots by seeking timelines to arbitrary timestamps; imperative JS callbacks do not reverse or jump deterministically.
- **ALWAYS tween CSS/SVG properties directly on GSAP:** `opacity`, `x`, `y`, `scale`, `scaleX`, `scaleY`, `color`, `backgroundColor`, `borderColor`.
- Register the composition timeline exactly as:
  ```js
  window.__timelines = window.__timelines || {};
  window.__timelines["part1"] = tl;
  ```
- Match `#main`, `#part1-host`, `#root`, and `#vo` `data-duration` attributes cleanly (`#main` / `#part1-host` >= `#vo` duration + `0.4s` closing buffer).

## 2. Layout, Typography & Contrast Gates
- **Reading text floor:** Keep all readable text `>= 28px` (`font-size: 28px` minimum). For purely decorative visual textures (like tiny matrix numbers or grid coordinates if ever used), attach `data-layout-ignore` or omit text inside pixel tiles.
- **No overlapping text:** Never slide an element containing text (like a `3×3` convolution kernel with `-1, 0, 1`) over another element containing text unless the underlying tiles have no text.
- **WCAG AA contrast (`>= 4.5:1`):** On dark cards (`#0F172A` / `#111827`), avoid muted slate `#64748B` for labels; use `#94A3B8` or `#CBD5E1` (`>= 5.5:1`).
- **Closing hold:** Keep the final line/card on screen for at least `2.0s` before the video ends.
- **No dead stretches:** Trigger a visual state change at least every `2.5–3.0s` (or mark intentional holds with `data-hold`).

## 3. Windows & Low-Memory Execution
- **Windows PowerShell:** Always invoke `npx.cmd` instead of `npx` (PowerShell's default ExecutionPolicy blocks `npx.ps1`).
- **Low-memory machines (`<= 8 GB` RAM):** HyperFrames automatically selects single-worker screenshot capture (`--no-low-memory-mode` should NOT be forced). Advise the user to close heavy browser tabs/apps before rendering long videos (`45s+`).
- **Mandatory render sequence (from `<video-dir>/project`):**
  1. `npx.cmd --yes hyperframes@0.8.226 snapshot . --at <t1,t2,...> --no-end -o ..\storyboard\frames`
  2. Inspect `..\storyboard\frames\contact-sheet.jpg` visually (`read_file`) and get user `"go"` (unless the user explicitly requested straight-through auto rendering).
  3. `npx.cmd --yes hyperframes@0.8.226 check` (confirm 0 errors).
  4. `npx.cmd --yes hyperframes@0.8.226 render . -o ..\renders\<name>_v01.mp4` (bump `v02`, `v03` — never overwrite).
