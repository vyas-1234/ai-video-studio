# Troubleshooting & Auto-Healing Playbook

| Symptom / Error | Root Cause | Fix |
| :--- | :--- | :--- |
| `HyperFrames requires Node.js >= 22 (current: 20.x)` | Older Node LTS installed | Run `bootstrap --install-missing yes` (`winget install OpenJS.NodeJS.22` / `brew install node@22`), then refresh `PATH`. |
| `npx.ps1 cannot be loaded because running scripts is disabled` | Windows PowerShell ExecutionPolicy | Call `npx.cmd` instead of `npx` in commands and scripts. |
| `ffmpeg` not found after `winget install Gyan.FFmpeg` | Current shell has stale `PATH` | Refresh `PATH` from Machine + User registry keys (handled automatically by `video_studio_cli.py`). |
| Colab `setInputFiles` blocked (`NAVIGATION_NEEDS_PERMISSION`) | Antigravity browser sandbox blocks automated uploads on `colab.research.google.com` | Use `<plugin-root>/assets/voice_clone_colab.ipynb` with Google Drive persistence (`MyDrive/ai-video-studio/ref_clean.wav`, migrating `MyDrive/ytb-edit-kit/ref_clean.wav`). Only on first-ever setup, ask user to click **Choose Files** once to upload their clip (Cell 2 auto-cleans & saves it); every future session loads from Drive automatically. |
| Colab `WARNING: GPU not enabled!` or slow generation | Colab defaulted to CPU runtime | Click **Runtime -> Change runtime type -> T4 GPU**, then re-run from Cell 1. |
| Colab `torchvision ... requires torch>=2.14.0, but you have torch 2.6.0` | `chatterbox-tts` pins `torch 2.6.0` against newer Colab `torchvision` | Install `chatterbox-tts torchvision==0.21.0` together and restart runtime if `torch` was already imported. |
| Blank frame at `t=0` in `storyboard.jpg` / `contact-sheet.jpg` | `words` shot only displays words spoken later in the clip (e.g. `1.2s`) | Include the opening spoken words in `lines=[...]` of Shot 0 so text animates on immediately at `0.0s`. |
| Whisper skipped a speech chunk (`! warning: >4.0s gap`) | `faster-whisper` (`small.en`) skipped a quiet/fast span | Extract that slice with `ffmpeg -ss <start> -to <end>`, run `transcribe.py` on the slice, and merge timestamps into `words.json` before `tighten.py`. |
| `edge-tts` fails or returns HTTP `429` | Network offline or transient rate limit | `video_studio_cli.py tts-instant` automatically rate-limits (`1.0s` min gap), retries with backoff, and falls back to OS TTS when `--fallback-offline yes`. |
