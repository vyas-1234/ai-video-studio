# AI Video Studio (Antigravity Plugin)

Turn any idea, script, voice recording, or talking-head video into a polished, captioned **educational explainer**, **product marketing video**, or **vertical Reel / YouTube video**—with **your own voice** or free neural narration, and zero paid video credits.

## 1-Minute Setup (For Anyone You Share This With)

[![Open Voice Studio in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/vyas-1234/ai-video-studio/blob/main/assets/voice_clone_colab.ipynb)

1. **Download or clone this repository, then install the plugin:**
   - **Windows (PowerShell):** Download ZIP (or `git clone https://github.com/vyas-1234/ai-video-studio.git`), open the folder, right-click `install.ps1` -> **Run with PowerShell**, or run:
     ```powershell
     git clone https://github.com/vyas-1234/ai-video-studio.git; cd ai-video-studio; powershell -ExecutionPolicy Bypass -File .\install.ps1
     ```
   - **macOS / Linux:**
     ```bash
     git clone https://github.com/vyas-1234/ai-video-studio.git && cd ai-video-studio && chmod +x install.sh && ./install.sh
     ```
2. **Open Antigravity** and ask for your video—Antigravity will automatically check & install any missing tools (`Node.js >= 22`, `FFmpeg`, `git`, `uv`, `ytb-edit-kit`) on first run.

## 4 Ways to Use Voice

1. **Your Cloned Voice — No Full Recording Needed (Free Google Colab T4 GPU):**
   - Open the 1-click Colab Voice Studio directly: [Open in Colab](https://colab.research.google.com/github/vyas-1234/ai-video-studio/blob/main/assets/voice_clone_colab.ipynb)
   - Upload **one 10–15 second voice clip** (`.wav`, `.mp3`, `.m4a`, or `.mp4`) once ever. **Step 2** cleans and saves `ref_clean.wav` permanently to your Google Drive (`MyDrive/ai-video-studio/ref_clean.wav`).
   - For every future video, Antigravity writes a script for your idea and fills **Step 3A** (`ChatterboxTTS`) using clean form inputs (no raw Python editing needed) to generate crisp narration in **your voice**.
2. **Your Own Recording -> Upgraded Studio Voice (Free Google Colab T4 GPU):**
   - Speak your whole script naturally into your phone or mic, then click **Play** on **Step 3B** (`ChatterboxVC`) in the same Colab Voice Studio. It keeps your exact pacing and emotion while cleaning noise and smoothing tone using your clean Drive voice reference.
3. **Your Own Recording -> Instant Local Studio Polish (Offline FFmpeg):**
   - Run `enhance-voice` locally to strip room noise, boost vocal clarity/warmth, trim dead-air pauses (`prep-audio`), and normalize to YouTube `-14 LUFS` with zero Colab needed.
4. **Instant Free Studio Narrator (`edge-tts`):**
   - Pick a built-in neural voice (`en-US-AndrewNeural`, `en-IN-PrabhatNeural`, etc.) with zero recording required.

## Example Prompts to Try
- *"Make a 30-second vertical Reel explaining how HTTPS works using my voice"* *(attach a 10s voice clip)*
- *"Create a 45-second product promo Reel for my SaaS app with free narration"*
- *"Upgrade my voice recording, remove pauses, and create an animated explainer around it"*

## Honest Scope
`ai-video-studio` creates **2D code-driven motion graphics, technical diagrams, charts, SaaS/UI mockups, word-synced captions, and edited talking-head/screen videos**. It does not turn a selfie into a 3D/AI avatar character (use Kling AI or GPU motion-transfer tools for that).
