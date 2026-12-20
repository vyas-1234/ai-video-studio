# AI Video Studio Rules

- **Honest Capability Boundary (Check First):** `ai-video-studio` renders 2D HTML/CSS/SVG/GSAP motion-graphic videos, charts, UI mockups, and edited camera/screen footage. It does **not** transform a person into a 3D/photorealistic AI character or perform AI motion-transfer onto synthetic avatars; when a user asks for that, stop before running `preflight` or `bootstrap`, explain the gap upfront, and route to `kling-ai` (if credits exist) or open-source GPU/Colab models (`LivePortrait`, `EchoMimicV2`, `Wan2.2`).
- **Preflight First:** For any in-scope video request, check prerequisites (`video_studio_cli.py preflight`) before building or rendering, especially Node.js >= 22, FFmpeg, `ytb-edit-kit`, and available system RAM.
- **Storyboard Before Full Render:** Unless the user explicitly asks for automated straight-through rendering, capture and inspect storyboard snapshots (`contact-sheet.jpg` / `storyboard.jpg`) and wait for user approval before running a full MP4 render.
- **Verify Before Claiming Done:** Run `hyperframes check` (0 errors) and `final_check.py` (when `ytb-edit-kit` is used) before reporting a rendered video as complete.
