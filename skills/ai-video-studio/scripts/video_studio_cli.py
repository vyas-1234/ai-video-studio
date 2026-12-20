#!/usr/bin/env python3
"""
AI Video Studio CLI helper for Antigravity.

Provides deterministic preflight checks, environment bootstrapping, voice sample
denoising, rate-limited neural TTS, Whisper audio prep, HyperFrames project
scaffolding, keyword-highlighted captions, caption burning, talking-head silence
trimming, and final render verification. All subcommands write JSON to `--output`.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any


class RateLimitError(RuntimeError):
    """Raised when an external service throttles requests (HTTP 429)."""


class FileRateLimiter:
    """Cross-process file-lock rate limiter using time.monotonic()."""

    def __init__(self, lock_name: str = "ai_video_studio_tts.lock", min_interval_sec: float = 1.0) -> None:
        self.min_interval_sec = min_interval_sec
        self.lock_path = pathlib.Path(tempfile.gettempdir()) / lock_name

    def acquire(self) -> None:
        """Block until at least `min_interval_sec` has elapsed since last call."""
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.lock_path, "a+", encoding="utf-8") as fh:
            self._lock_file(fh)
            try:
                fh.seek(0)
                raw = fh.read().strip()
                last_ts = float(raw) if raw else 0.0
                now = time.monotonic()
                elapsed = now - last_ts
                if last_ts > 0 and elapsed < self.min_interval_sec:
                    wait = self.min_interval_sec - elapsed
                    print(f"[rate-limit] waiting {wait:.2f}s before request", file=sys.stderr)
                    time.sleep(wait)
                fh.seek(0)
                fh.truncate()
                fh.write(f"{time.monotonic():.6f}")
                fh.flush()
            finally:
                self._unlock_file(fh)

    @staticmethod
    def _lock_file(fh: Any) -> None:
        if os.name == "nt":
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)

    @staticmethod
    def _unlock_file(fh: Any) -> None:
        if os.name == "nt":
            import msvcrt

            fh.seek(0)
            try:
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def refresh_windows_path() -> None:
    """Refresh PATH from Windows registry and common tool install dirs."""
    if os.name != "nt":
        return
    try:
        import winreg

        parts: list[str] = []
        for root, subkey in (
            (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
            (winreg.HKEY_CURRENT_USER, r"Environment"),
        ):
            try:
                with winreg.OpenKey(root, subkey) as key:
                    val, _ = winreg.QueryValueEx(key, "Path")
                    if val:
                        parts.append(os.path.expandvars(val))
            except OSError:
                pass
        fallback_dirs = [
            os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links"),
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\cmd"),
            os.path.expandvars(r"%ProgramFiles%\Git\cmd"),
            os.path.expandvars(r"%ProgramFiles%\nodejs"),
            os.path.expandvars(r"%USERPROFILE%\.local\bin"),
        ]
        for d in fallback_dirs:
            if d and os.path.isdir(d) and d not in parts:
                parts.append(d)
        if parts:
            os.environ["PATH"] = ";".join(parts) + ";" + os.environ.get("PATH", "")
    except Exception:
        pass


def resolve_kit_root(explicit: str | None) -> pathlib.Path:
    """Resolve ytb-edit-kit path explicitly or across standard user locations."""
    if explicit:
        return pathlib.Path(explicit).expanduser().resolve()
    home = pathlib.Path.home()
    candidates = [
        pathlib.Path.cwd() / "ytb-edit-kit",
        home / "Antigravity-Video-Editor" / "ytb-edit-kit",
        home / ".gemini" / "antigravity" / "scratch" / "Antigravity-Video-Editor" / "ytb-edit-kit",
        home / "ytb-edit-kit",
    ]
    for c in candidates:
        if (c / "tools" / "edit_kit" / "build.py").exists():
            return c.resolve()
    return candidates[1].resolve()


def which_bin(name: str) -> str | None:
    """Resolve executable path, preferring `.cmd` on Windows for npm/npx."""
    if os.name == "nt" and name in ("npm", "npx"):
        cmd_hit = shutil.which(f"{name}.cmd")
        if cmd_hit:
            return cmd_hit
    return shutil.which(name)


def run_cmd(cmd: list[str], cwd: pathlib.Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run a command cleanly and capture stdout/stderr text."""
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def write_json(output_path: str, payload: dict[str, Any]) -> None:
    """Write structured JSON payload to `--output` and print short confirmation."""
    out = pathlib.Path(output_path).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    print(f"Success! Output written to: {out}")


def get_memory_gb() -> tuple[float | None, float | None]:
    """Return (total_gb, available_gb) using OS APIs without external deps."""
    if os.name == "nt":
        class MEMORYSTATUSEX(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        stat = MEMORYSTATUSEX()
        stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return (
                round(stat.ullTotalPhys / (1024**3), 2),
                round(stat.ullAvailPhys / (1024**3), 2),
            )
    elif hasattr(os, "sysconf"):
        try:
            pages = os.sysconf("SC_PHYS_PAGES")
            avail = os.sysconf("SC_AVPHYS_PAGES")
            size = os.sysconf("SC_PAGE_SIZE")
            return round((pages * size) / (1024**3), 2), round((avail * size) / (1024**3), 2)
        except (ValueError, OSError):
            pass
    return None, None


def parse_node_major(version_str: str) -> int | None:
    m = re.search(r"v?(\d+)\.", version_str or "")
    return int(m.group(1)) if m else None


def find_kit_python(kit_root: pathlib.Path) -> str:
    """Return `.venv` python inside `kit_root` if present, else `sys.executable`."""
    candidates = [
        kit_root / ".venv" / "Scripts" / "python.exe",
        kit_root / ".venv" / "bin" / "python",
    ]
    for c in candidates:
        if c.exists():
            return str(c)
    return sys.executable


def cmd_preflight(args: argparse.Namespace) -> int:
    refresh_windows_path()
    total_gb, avail_gb = get_memory_gb()
    low_memory = total_gb is not None and total_gb <= 8.5

    node_bin = which_bin("node")
    node_ver = None
    node_ok = False
    if node_bin:
        res = run_cmd([node_bin, "-v"], check=False)
        node_ver = res.stdout.strip()
        major = parse_node_major(node_ver)
        node_ok = major is not None and major >= 22

    npx_bin = which_bin("npx")
    ffmpeg_bin = which_bin("ffmpeg")
    ffprobe_bin = which_bin("ffprobe")
    git_bin = which_bin("git")
    uv_bin = which_bin("uv")

    gpu_info = None
    nvidia_smi = which_bin("nvidia-smi")
    if nvidia_smi:
        gres = run_cmd([nvidia_smi, "--query-gpu=name,memory.total", "--format=csv,noheader"], check=False)
        if gres.returncode == 0 and gres.stdout.strip():
            gpu_info = gres.stdout.strip()

    kit_root = resolve_kit_root(args.kit_root)
    kit_exists = (kit_root / "tools" / "edit_kit" / "build.py").exists()
    kit_venv_ok = (kit_root / ".venv" / "Scripts" / "python.exe").exists() or (kit_root / ".venv" / "bin" / "python").exists()

    missing: list[str] = []
    if not node_ok:
        missing.append("nodejs>=22")
    if not npx_bin:
        missing.append("npx")
    if not ffmpeg_bin or not ffprobe_bin:
        missing.append("ffmpeg")
    if not git_bin:
        missing.append("git")
    if not uv_bin:
        missing.append("uv")
    if not kit_exists:
        missing.append("ytb-edit-kit")
    elif not kit_venv_ok:
        missing.append("ytb-edit-kit-venv")

    payload = {
        "os": platform.system(),
        "arch": platform.machine(),
        "memory_gb": {"total": total_gb, "available": avail_gb, "low_memory_mode": low_memory},
        "gpu": gpu_info,
        "tools": {
            "node": {"path": node_bin, "version": node_ver, "meets_min_22": node_ok},
            "npx": {"path": npx_bin, "use_cmd_on_windows": os.name == "nt"},
            "ffmpeg": {"path": ffmpeg_bin},
            "ffprobe": {"path": ffprobe_bin},
            "git": {"path": git_bin},
            "uv": {"path": uv_bin},
        },
        "ytb_edit_kit": {
            "root": str(kit_root),
            "installed": kit_exists,
            "venv_ready": kit_venv_ok,
        },
        "missing": missing,
        "ready": len(missing) == 0,
        "recommendations": [
            "Close heavy background apps if available RAM is under 2 GB before HyperFrames renders." if (avail_gb is not None and avail_gb < 2.0) else None,
            "Use npx.cmd instead of npx in Windows PowerShell to avoid execution-policy errors." if os.name == "nt" else None,
        ],
    }
    payload["recommendations"] = [r for r in payload["recommendations"] if r]
    write_json(args.output, payload)
    return 0


def cmd_bootstrap(args: argparse.Namespace) -> int:
    refresh_windows_path()
    workspace = pathlib.Path(args.workspace).resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    kit_root = resolve_kit_root(args.kit_root) if args.kit_root else (workspace / "ytb-edit-kit")
    actions: list[str] = []

    if args.install_missing == "yes":
        if os.name == "nt" and which_bin("winget"):
            node_bin = which_bin("node")
            node_ok = bool(node_bin and (parse_node_major(run_cmd([node_bin, "-v"], check=False).stdout) or 0) >= 22)
            if not node_ok:
                r = run_cmd(["winget", "install", "--id", "OpenJS.NodeJS.22", "-e", "--accept-package-agreements", "--accept-source-agreements"], check=False)
                actions.append(f"winget Node.js 22 exit={r.returncode}")
            if not which_bin("ffmpeg"):
                r = run_cmd(["winget", "install", "--id", "Gyan.FFmpeg", "-e", "--accept-package-agreements", "--accept-source-agreements"], check=False)
                actions.append(f"winget FFmpeg exit={r.returncode}")
            if not which_bin("git"):
                r = run_cmd(["winget", "install", "--id", "Git.Git", "-e", "--accept-package-agreements", "--accept-source-agreements"], check=False)
                actions.append(f"winget Git exit={r.returncode}")
            if not which_bin("uv"):
                r = run_cmd(["winget", "install", "--id", "astral-sh.uv", "-e", "--accept-package-agreements", "--accept-source-agreements"], check=False)
                actions.append(f"winget uv exit={r.returncode}")
            refresh_windows_path()
        elif sys.platform == "darwin" and which_bin("brew"):
            if not which_bin("ffmpeg"):
                r = run_cmd(["brew", "install", "ffmpeg"], check=False)
                actions.append(f"brew ffmpeg exit={r.returncode}")
            node_bin = which_bin("node")
            node_ok = bool(node_bin and (parse_node_major(run_cmd([node_bin, "-v"], check=False).stdout) or 0) >= 22)
            if not node_ok:
                r = run_cmd(["brew", "install", "node@22"], check=False)
                actions.append(f"brew node@22 exit={r.returncode}")
            if not which_bin("uv"):
                r = run_cmd(["brew", "install", "uv"], check=False)
                actions.append(f"brew uv exit={r.returncode}")

    if not (kit_root / "tools" / "edit_kit" / "build.py").exists():
        git_bin = which_bin("git")
        if not git_bin:
            raise RuntimeError("git is required to clone ytb-edit-kit")
        kit_root.parent.mkdir(parents=True, exist_ok=True)
        run_cmd([git_bin, "clone", "https://github.com/Mohcen56/ytb-edit-kit.git", str(kit_root)])
        actions.append(f"cloned ytb-edit-kit into {kit_root}")

    venv_py = find_kit_python(kit_root)
    if not (kit_root / ".venv").exists():
        uv_bin = which_bin("uv")
        if uv_bin:
            run_cmd([uv_bin, "venv", ".venv"], cwd=kit_root)
            venv_py = find_kit_python(kit_root)
            run_cmd([uv_bin, "pip", "install", "--python", venv_py, "-r", "requirements.txt"], cwd=kit_root)
            actions.append("created .venv and installed requirements via uv")
        else:
            run_cmd([sys.executable, "-m", "venv", ".venv"], cwd=kit_root)
            venv_py = find_kit_python(kit_root)
            run_cmd([venv_py, "-m", "pip", "install", "-r", "requirements.txt"], cwd=kit_root)
            actions.append("created .venv and installed requirements via pip")

    write_json(args.output, {"workspace": str(workspace), "kit_root": str(kit_root), "python": venv_py, "actions": actions})
    return 0


def detect_speech_start(ffmpeg_bin: str, ffprobe_bin: str | None, src: pathlib.Path, clip_duration: float) -> float:
    """Find the start offset (sec) of clean speech by skipping leading silence."""
    total_dur = None
    if ffprobe_bin:
        pr = run_cmd([ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)], check=False)
        if pr.returncode == 0 and pr.stdout.strip():
            try:
                total_dur = float(pr.stdout.strip())
            except ValueError:
                total_dur = None

    sd = run_cmd([ffmpeg_bin, "-hide_banner", "-i", str(src), "-af", "silencedetect=noise=-35dB:d=0.35", "-f", "null", "-"], check=False)
    start_sec = 0.0
    m_start = re.search(r"silence_start:\s*([\d.]+)", sd.stderr)
    m_end = re.search(r"silence_end:\s*([\d.]+)", sd.stderr)
    if m_start and m_end:
        try:
            s_start = float(m_start.group(1))
            s_end = float(m_end.group(1))
            if s_start <= 0.35:
                start_sec = max(0.0, s_end - 0.1)
        except ValueError:
            start_sec = 0.0

    if total_dur is not None and total_dur > clip_duration:
        start_sec = min(start_sec, max(0.0, total_dur - clip_duration))
    elif total_dur is not None and total_dur <= clip_duration:
        start_sec = 0.0
    return round(start_sec, 3)


def cmd_prep_voice_sample(args: argparse.Namespace) -> int:
    refresh_windows_path()
    ffmpeg_bin = which_bin("ffmpeg")
    ffprobe_bin = which_bin("ffprobe")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found on PATH; run preflight/bootstrap first.")
    src = pathlib.Path(args.input).resolve()
    dst = pathlib.Path(args.output_wav).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not src.exists():
        raise FileNotFoundError(f"Input media not found: {src}")

    if str(args.start).strip().lower() == "auto":
        start_sec = detect_speech_start(ffmpeg_bin, ffprobe_bin, src, float(args.duration))
    else:
        start_sec = max(0.0, float(args.start))

    run_cmd([
        ffmpeg_bin, "-y", "-i", str(src),
        "-ss", str(start_sec), "-t", str(args.duration),
        "-af", "highpass=f=85,lowpass=f=7800,afftdn=nf=-24,acompressor=threshold=-20dB:ratio=2.5:attack=10:release=120,loudnorm=I=-16:TP=-1.5",
        "-ar", "24000", "-ac", "1", str(dst), "-loglevel", "error",
    ])
    write_json(args.output, {
        "input": str(src),
        "output_wav": str(dst),
        "start_used_sec": start_sec,
        "duration_requested_sec": float(args.duration),
        "bytes": dst.stat().st_size,
        "sample_rate": 24000,
        "channels": 1,
    })
    return 0


def cmd_enhance_voice(args: argparse.Namespace) -> int:
    """Apply studio speech cleanup, gentle EQ warmth, compression, and -14 LUFS loudness locally."""
    refresh_windows_path()
    ffmpeg_bin = which_bin("ffmpeg")
    ffprobe_bin = which_bin("ffprobe")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found on PATH; run preflight/bootstrap first.")
    src = pathlib.Path(args.input).resolve()
    dst = pathlib.Path(args.output_wav).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not src.exists():
        raise FileNotFoundError(f"Input media not found: {src}")

    if args.strength == "light":
        chain = "highpass=f=80,afftdn=nf=-18,loudnorm=I=-14:TP=-1.5:LRA=9"
    else:
        chain = (
            "highpass=f=85,lowpass=f=12000,afftdn=nf=-24,"
            "equalizer=f=220:width_type=q:width=1.2:g=2,"
            "equalizer=f=3500:width_type=q:width=1.5:g=2.5,"
            "acompressor=threshold=-18dB:ratio=2.5:attack=8:release=120,"
            "loudnorm=I=-14:TP=-1.5:LRA=9"
        )

    run_cmd([
        ffmpeg_bin, "-y", "-i", str(src), "-vn",
        "-af", chain, "-ar", "48000", "-ac", "1",
        str(dst), "-loglevel", "error",
    ])

    dur = None
    if ffprobe_bin and dst.exists():
        pr = run_cmd([ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(dst)], check=False)
        if pr.returncode == 0 and pr.stdout.strip():
            dur = round(float(pr.stdout.strip()), 3)

    write_json(args.output, {
        "input": str(src),
        "output_wav": str(dst),
        "strength": args.strength,
        "duration_sec": dur,
        "bytes": dst.stat().st_size,
    })
    return 0


def cmd_colab_snippet(args: argparse.Namespace) -> int:
    """Format a script file into a single-line Colab Form string and copy-paste Python block."""
    script_path = pathlib.Path(args.script_file).resolve()
    if not script_path.exists():
        raise FileNotFoundError(f"Script file not found: {script_path}")
    text = script_path.read_text(encoding="utf-8-sig").strip()
    if not text:
        raise ValueError("Script file is empty.")
    one_line = " ".join(ln.strip() for ln in text.splitlines() if ln.strip())
    safe_text = one_line.replace("\\", "\\\\").replace('"', '\\"')
    safe_out = re.sub(r"[^a-zA-Z0-9_.-]+", "_", args.out_name).strip("_") or "cloned_voice.wav"
    if not safe_out.lower().endswith(".wav"):
        safe_out += ".wav"
    snippet = f'OUT_FILE = "{safe_out}"\nSCRIPT = "{safe_text}"'
    write_json(args.output, {
        "script_file": str(script_path),
        "out_name": safe_out,
        "form_script_text": one_line,
        "colab_paste_block": snippet,
    })
    return 0


def synthesize_offline_tts(script_path: pathlib.Path, out_mp3: pathlib.Path, ffmpeg_bin: str) -> str:
    """Fallback offline OS TTS reading directly from `script_path` (no shell injection)."""
    wav_tmp = out_mp3.with_suffix(".tmp_tts.wav")
    try:
        if os.name == "nt":
            sp_escaped = str(script_path).replace("'", "''")
            wav_escaped = str(wav_tmp).replace("'", "''")
            ps_script = (
                "Add-Type -AssemblyName System.Speech; "
                f"$txt = Get-Content -Raw -Encoding UTF8 '{sp_escaped}'; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$s.Rate = 0; "
                f"$s.SetOutputToWaveFile('{wav_escaped}'); "
                "$s.Speak($txt); $s.Dispose()"
            )
            run_cmd(["powershell", "-NoProfile", "-Command", ps_script])
            run_cmd([ffmpeg_bin, "-y", "-i", str(wav_tmp), "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3), "-loglevel", "error"])
            return "windows-system-speech"
        if sys.platform == "darwin" and which_bin("say"):
            aiff_tmp = out_mp3.with_suffix(".tmp_tts.aiff")
            run_cmd(["say", "-f", str(script_path), "-o", str(aiff_tmp)])
            run_cmd([ffmpeg_bin, "-y", "-i", str(aiff_tmp), "-c:a", "libmp3lame", "-q:a", "2", str(out_mp3), "-loglevel", "error"])
            aiff_tmp.unlink(missing_ok=True)
            return "macos-say"
        raise RuntimeError("No offline OS TTS engine available.")
    finally:
        wav_tmp.unlink(missing_ok=True)


def cmd_tts_instant(args: argparse.Namespace) -> int:
    refresh_windows_path()
    script_path = pathlib.Path(args.script_file).resolve()
    out_mp3 = pathlib.Path(args.output_mp3).resolve()
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    text = script_path.read_text(encoding="utf-8-sig").strip()
    if not text:
        raise ValueError("Script file is empty.")

    uv_bin = which_bin("uv")
    ffmpeg_bin = which_bin("ffmpeg")
    limiter = FileRateLimiter(min_interval_sec=1.0)
    engine = "edge-tts"

    if uv_bin:
        last_err = ""
        for attempt in range(3):
            limiter.acquire()
            cmd = [
                uv_bin, "run", "--with", "edge-tts", "edge-tts",
                "--voice", args.voice,
                f"--rate={args.rate}",
                "--text", text,
                "--write-media", str(out_mp3),
            ]
            res = run_cmd(cmd, check=False)
            if res.returncode == 0 and out_mp3.exists() and out_mp3.stat().st_size > 0:
                break
            last_err = (res.stderr or res.stdout or "").strip()
            if "429" in last_err or "Too Many Requests" in last_err:
                if attempt == 2:
                    if args.fallback_offline == "yes" and ffmpeg_bin:
                        engine = synthesize_offline_tts(script_path, out_mp3, ffmpeg_bin)
                        break
                    raise RateLimitError(f"edge-tts HTTP 429 rate limited (min interval 1.0s): {last_err}")
            if attempt < 2:
                backoff = 2**attempt
                print(f"[tts-instant] attempt {attempt+1} failed, retrying in {backoff}s: {last_err}", file=sys.stderr)
                time.sleep(backoff)
        else:
            if args.fallback_offline == "yes" and ffmpeg_bin:
                engine = synthesize_offline_tts(script_path, out_mp3, ffmpeg_bin)
            else:
                raise RuntimeError(f"edge-tts failed after retries: {last_err}")
    elif args.fallback_offline == "yes" and ffmpeg_bin:
        engine = synthesize_offline_tts(script_path, out_mp3, ffmpeg_bin)
    else:
        raise RuntimeError("uv not found for edge-tts and offline fallback disabled.")

    dur = None
    ffprobe_bin = which_bin("ffprobe")
    if ffprobe_bin and out_mp3.exists():
        pr = run_cmd([ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out_mp3)], check=False)
        if pr.returncode == 0 and pr.stdout.strip():
            dur = round(float(pr.stdout.strip()), 3)

    write_json(args.output, {
        "engine": engine,
        "voice": args.voice if engine == "edge-tts" else engine,
        "output_mp3": str(out_mp3),
        "duration_sec": dur,
        "bytes": out_mp3.stat().st_size,
    })
    return 0


def cmd_prep_audio(args: argparse.Namespace) -> int:
    refresh_windows_path()
    ffmpeg_bin = which_bin("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found on PATH.")
    kit_root = resolve_kit_root(args.kit_root)
    video_dir = pathlib.Path(args.video_dir).resolve()
    py = find_kit_python(kit_root)

    if not (video_dir / "audio").exists():
        run_cmd([py, str(kit_root / "tools" / "edit_kit" / "new_video.py"), str(video_dir)], cwd=kit_root)

    src = pathlib.Path(args.input).resolve()
    audio_dir = video_dir / "audio"
    voice_mp3 = audio_dir / "voice.mp3"
    run_cmd([ffmpeg_bin, "-y", "-i", str(src), "-vn", "-c:a", "libmp3lame", "-q:a", "2", str(voice_mp3), "-loglevel", "error"])

    transcribe_cmd = [py, str(kit_root / "tools" / "transcribe.py"), "voice.mp3"]
    if args.script_file:
        script_src = pathlib.Path(args.script_file).resolve()
        script_dst = (video_dir / "script.txt").resolve()
        if script_src != script_dst:
            shutil.copyfile(script_src, script_dst)
        transcribe_cmd.append(str(script_dst))

    tr_res = run_cmd(transcribe_cmd, cwd=audio_dir)
    ti_res = run_cmd([py, str(kit_root / "tools" / "tighten.py")], cwd=audio_dir)

    words_tight = json.loads((audio_dir / "words_tight.json").read_text(encoding="utf-8-sig"))
    cuts = json.loads((audio_dir / "cuts.json").read_text(encoding="utf-8-sig"))
    word_count = sum(len(seg["words"]) for seg in words_tight)
    warnings = [ln.strip() for ln in tr_res.stdout.splitlines() if "! warning:" in ln]

    write_json(args.output, {
        "video_dir": str(video_dir),
        "voice_mp3": str(voice_mp3),
        "voice_tight_wav": str(audio_dir / "voice_tight.wav"),
        "words_tight_json": str(audio_dir / "words_tight.json"),
        "cuts_json": str(audio_dir / "cuts.json"),
        "word_count": word_count,
        "segments_kept": len(cuts.get("segments_kept", [])),
        "tighten_summary": ti_res.stdout.strip(),
        "whisper_warnings": warnings,
    })
    return 0


def cmd_scaffold_project(args: argparse.Namespace) -> int:
    """Scaffold a HyperFrames project folder with fonts, audio, and entry HTML."""
    refresh_windows_path()
    kit_root = resolve_kit_root(args.kit_root)
    video_dir = pathlib.Path(args.video_dir).resolve()
    project_dir = video_dir / "project"
    template_dir = kit_root / "tools" / "edit_kit" / "project_template"

    (video_dir / "storyboard" / "frames").mkdir(parents=True, exist_ok=True)
    (video_dir / "renders").mkdir(parents=True, exist_ok=True)
    (project_dir / "compositions").mkdir(parents=True, exist_ok=True)
    (project_dir / "assets" / "fonts").mkdir(parents=True, exist_ok=True)

    for fname in ("package.json", "hyperframes.json"):
        src = template_dir / fname
        if src.exists():
            shutil.copy2(src, project_dir / fname)

    # Copy cached fonts once if already built in another kit video, else HyperFrames fetches at compile/check.
    for existing_fonts in kit_root.glob("videos/*/project/assets/fonts/*"):
        if existing_fonts.is_file():
            dst_font = project_dir / "assets" / "fonts" / existing_fonts.name
            if not dst_font.exists():
                shutil.copy2(existing_fonts, dst_font)

    vo_src = video_dir / "audio" / "voice_tight.wav"
    if not vo_src.exists():
        raise FileNotFoundError(f"voice_tight.wav not found at {vo_src}; run prep-audio first.")
    shutil.copy2(vo_src, project_dir / "assets" / "voice_tight.wav")

    vo_dur = args.duration
    ffprobe_bin = which_bin("ffprobe")
    if ffprobe_bin:
        pr = run_cmd([ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(vo_src)], check=False)
        if pr.returncode == 0 and pr.stdout.strip():
            vo_dur = round(float(pr.stdout.strip()), 3)

    comp_dur = round(max(float(args.duration), float(vo_dur) + 0.5), 3)
    w, h = (1080, 1920) if args.format == "9:16" else (1920, 1080)

    index_html = f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={w}, height={h}" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: {w}px; height: {h}px; overflow: hidden; background: {args.bg}; }}
    </style>
  </head>
  <body>
    <div id="main" data-composition-id="main" data-start="0" data-duration="{comp_dur:.3f}" data-width="{w}" data-height="{h}">
      <div id="part1-host" class="clip" data-composition-src="compositions/part1.html" data-composition-id="part1" data-start="0.0" data-duration="{comp_dur:.3f}" data-track-index="1" data-track-kind="graphics"></div>
      <audio id="vo" class="clip" src="assets/voice_tight.wav" data-start="0" data-duration="{vo_dur:.3f}" data-media-start="0.000" data-track-index="20" data-volume="1"></audio>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
    (project_dir / "index.html").write_text(index_html, encoding="utf-8")

    part1_path = project_dir / "compositions" / "part1.html"
    if not part1_path.exists():
        part1_path.write_text(
            f'<template id="part1-template">\n<div id="root" data-composition-id="part1" data-width="{w}" data-height="{h}" data-start="0" data-duration="{comp_dur:.3f}">\n'
            f'<style>#root {{ background: {args.bg}; overflow: hidden; }}</style>\n'
            f'<script>\n(function () {{\n  const tl = gsap.timeline({{ paused: true }});\n  window.__timelines = window.__timelines || {{}};\n  window.__timelines["part1"] = tl;\n}})();\n</script>\n</div>\n</template>\n',
            encoding="utf-8",
        )

    write_json(args.output, {
        "project_dir": str(project_dir),
        "index_html": str(project_dir / "index.html"),
        "part1_html": str(part1_path),
        "width": w,
        "height": h,
        "audio_duration": vo_dur,
        "composition_duration": comp_dur,
    })
    return 0


def match_keywords(words_json: pathlib.Path, keywords_csv: str) -> list[dict[str, Any]]:
    """Match single words and multi-word/hyphenated keyword phrases against words_tight.json."""
    segs = json.loads(words_json.read_text(encoding="utf-8-sig"))
    flat = [w for seg in segs for w in seg.get("words", [])]
    norm_tokens = [re.sub(r"[^a-z0-9]", "", w["w"].lower()) for w in flat]

    phrases = [
        [re.sub(r"[^a-z0-9]", "", tok) for tok in re.split(r"[\s\-]+", kw.strip().lower()) if re.sub(r"[^a-z0-9]", "", tok)]
        for kw in keywords_csv.split(",")
        if kw.strip()
    ]
    phrases = [p for p in phrases if p]

    matched: list[dict[str, Any]] = []
    seen_indices: set[int] = set()
    for p in phrases:
        plen = len(p)
        for i in range(0, len(norm_tokens) - plen + 1):
            if norm_tokens[i : i + plen] == p:
                for k in range(plen):
                    idx = i + k
                    w = flat[idx]
                    if idx not in seen_indices:
                        seen_indices.add(idx)
                        matched.append({"word": w["w"], "start": w["s"]})
    return matched


def burn_ass_onto_mp4(ffmpeg_bin: str, ass_path: pathlib.Path, mp4_in: pathlib.Path, mp4_out: pathlib.Path) -> None:
    """Burn ASS subtitles safely across any Windows drive/path by executing inside ass_path.parent."""
    mp4_out.parent.mkdir(parents=True, exist_ok=True)
    run_cmd([ffmpeg_bin, "-y", "-i", str(mp4_in), "-vf", f"ass={ass_path.name}", "-c:a", "copy", str(mp4_out), "-loglevel", "error"], cwd=ass_path.parent)


def cmd_captions(args: argparse.Namespace) -> int:
    refresh_windows_path()
    kit_root = resolve_kit_root(args.kit_root)
    words_json = pathlib.Path(args.words_json).resolve()
    out_prefix = pathlib.Path(args.out_prefix).resolve()
    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    py = find_kit_python(kit_root)

    size_str = "1080x1920" if args.format == "9:16" else "1920x1080"
    cmd = [
        py, str(kit_root / "tools" / "captions.py"),
        str(words_json), str(out_prefix),
        "--size", size_str,
        "--max", str(args.max_chars),
    ]

    keywords_matched = match_keywords(words_json, args.keywords) if args.keywords else []
    for item in keywords_matched:
        cmd.extend(["--key", f"{item['start']:.2f}"])

    res = run_cmd(cmd, cwd=kit_root)
    srt_path = pathlib.Path(f"{out_prefix}.srt")
    ass_path = pathlib.Path(f"{out_prefix}.ass")

    # Strip tighten.py cut markers (<-, ●) so they never leak into rendered subtitles.
    for sub_file in (srt_path, ass_path):
        if sub_file.exists():
            raw_sub = sub_file.read_text(encoding="utf-8-sig")
            cleaned_sub = raw_sub.replace("<-", "").replace("\u25cf", "")
            if cleaned_sub != raw_sub:
                sub_file.write_text(cleaned_sub, encoding="utf-8")

    burned_path = None
    if args.burn_input and args.burn_output:
        ffmpeg_bin = which_bin("ffmpeg")
        if not ffmpeg_bin:
            raise RuntimeError("ffmpeg not found for burning captions.")
        burn_in = pathlib.Path(args.burn_input).resolve()
        burn_out = pathlib.Path(args.burn_output).resolve()
        burn_ass_onto_mp4(ffmpeg_bin, ass_path, burn_in, burn_out)
        burned_path = str(burn_out)

    write_json(args.output, {
        "srt": str(srt_path),
        "ass": str(ass_path),
        "format": args.format,
        "size": size_str,
        "keywords_matched": keywords_matched,
        "burned_mp4": burned_path,
        "summary": res.stdout.strip(),
    })
    return 0


def cmd_burn_captions(args: argparse.Namespace) -> int:
    """Burn an existing .ass file onto an MP4 without regenerating captions."""
    refresh_windows_path()
    ffmpeg_bin = which_bin("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found on PATH.")
    ass_path = pathlib.Path(args.ass_file).resolve()
    mp4_in = pathlib.Path(args.input_mp4).resolve()
    mp4_out = pathlib.Path(args.output_mp4).resolve()
    if not ass_path.exists():
        raise FileNotFoundError(f"ASS file not found: {ass_path}")
    if not mp4_in.exists():
        raise FileNotFoundError(f"Input MP4 not found: {mp4_in}")

    burn_ass_onto_mp4(ffmpeg_bin, ass_path, mp4_in, mp4_out)
    write_json(args.output, {"ass_file": str(ass_path), "input_mp4": str(mp4_in), "output_mp4": str(mp4_out), "bytes": mp4_out.stat().st_size})
    return 0


def cmd_apply_cuts_to_video(args: argparse.Namespace) -> int:
    refresh_windows_path()
    ffmpeg_bin = which_bin("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError("ffmpeg not found on PATH.")
    raw_mp4 = pathlib.Path(args.raw_video).resolve()
    cuts_json = pathlib.Path(args.cuts_json).resolve()
    out_mp4 = pathlib.Path(args.output_mp4).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    cuts = json.loads(cuts_json.read_text(encoding="utf-8-sig"))
    segs = cuts.get("segments_kept", [])
    if not segs:
        raise ValueError("No segments_kept found in cuts.json")

    lines: list[str] = []
    concat_inputs: list[str] = []
    for idx, (start, end) in enumerate(segs):
        dur = max(0.03, float(end) - float(start))
        lines.append(f"[0:v]trim=start={start:.3f}:end={end:.3f},setpts=PTS-STARTPTS[v{idx}]")
        lines.append(
            f"[0:a]atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:d=0.012,afade=t=out:st={max(0.0, dur-0.012):.3f}:d=0.012[a{idx}]"
        )
        concat_inputs.append(f"[v{idx}][a{idx}]")

    vd = run_cmd([ffmpeg_bin, "-hide_banner", "-i", str(raw_mp4), "-af", "volumedetect", "-f", "null", "-"], check=False)
    max_vol_m = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vd.stderr)
    has_signal = bool(max_vol_m and float(max_vol_m.group(1)) > -70.0)

    lines.append("".join(concat_inputs) + f"concat=n={len(segs)}:v=1:a=1[vout][araw]")
    if has_signal:
        lines.append("[araw]loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000[aout]")
    else:
        lines.append("[araw]aresample=48000[aout]")

    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
        tf.write(";\n".join(lines))
        filter_file = pathlib.Path(tf.name)

    try:
        run_cmd([
            ffmpeg_bin, "-y", "-i", str(raw_mp4),
            "-filter_complex_script", str(filter_file),
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
            "-c:a", "aac", "-b:a", "192k",
            str(out_mp4), "-loglevel", "error",
        ])
    finally:
        filter_file.unlink(missing_ok=True)

    write_json(args.output, {
        "raw_video": str(raw_mp4),
        "output_mp4": str(out_mp4),
        "segments_kept": len(segs),
        "bytes": out_mp4.stat().st_size,
    })
    return 0


def cmd_final_check(args: argparse.Namespace) -> int:
    """Run ytb-edit-kit's final_check.py to verify word clarity and LUFS loudness."""
    refresh_windows_path()
    kit_root = resolve_kit_root(args.kit_root)
    video_dir = pathlib.Path(args.video_dir).resolve()
    render_mp4 = pathlib.Path(args.render_mp4).resolve()
    py = find_kit_python(kit_root)
    script = kit_root / "tools" / "edit_kit" / "final_check.py"

    res = run_cmd([py, str(script), str(video_dir), str(render_mp4)], cwd=kit_root)
    out_text = res.stdout.strip()

    match_pct = None
    m = re.search(r"match\s+([\d.]+)%", out_text)
    if m:
        match_pct = float(m.group(1))
    lufs = None
    lm = re.search(r"loudness\s+([-\d.]+)\s+LUFS", out_text)
    if lm:
        lufs = float(lm.group(1))

    write_json(args.output, {
        "video_dir": str(video_dir),
        "render_mp4": str(render_mp4),
        "word_match_pct": match_pct,
        "loudness_lufs": lufs,
        "report": out_text,
    })
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="AI Video Studio helper CLI")
    sub = p.add_subparsers(dest="command", required=True)

    s1 = sub.add_parser("preflight", help="Check system prerequisites and memory profile")
    s1.add_argument("--kit-root", default=None, help="Path to ytb-edit-kit repo (auto-discovers if omitted)")
    s1.add_argument("--output", required=True, help="Path to output JSON file")
    s1.set_defaults(func=cmd_preflight)

    s2 = sub.add_parser("bootstrap", help="Install missing deps and clone ytb-edit-kit")
    s2.add_argument("--workspace", required=True, help="Workspace directory for ytb-edit-kit")
    s2.add_argument("--kit-root", help="Optional custom path for ytb-edit-kit (defaults to <workspace>/ytb-edit-kit)")
    s2.add_argument("--install-missing", required=True, choices=["yes", "no"], help="Whether to auto-install missing system tools")
    s2.add_argument("--output", required=True, help="Path to output JSON file")
    s2.set_defaults(func=cmd_bootstrap)

    s3 = sub.add_parser("prep-voice-sample", help="Extract & denoise a 24kHz mono reference sample")
    s3.add_argument("--input", required=True, help="Source audio or video file")
    s3.add_argument("--start", default="auto", help="Start offset in seconds or 'auto' to skip leading silence")
    s3.add_argument("--duration", type=float, default=11.0, help="Clip duration in seconds (recommended 10-12)")
    s3.add_argument("--output-wav", required=True, help="Output WAV path")
    s3.add_argument("--output", required=True, help="Path to output JSON file")
    s3.set_defaults(func=cmd_prep_voice_sample)

    s3b = sub.add_parser("enhance-voice", help="Clean background noise, warm EQ, and normalize user speech locally")
    s3b.add_argument("--input", required=True, help="Source audio or video recording")
    s3b.add_argument("--strength", default="studio", choices=["light", "studio"], help="Enhancement preset")
    s3b.add_argument("--output-wav", required=True, help="Enhanced 48kHz WAV output path")
    s3b.add_argument("--output", required=True, help="Path to output JSON file")
    s3b.set_defaults(func=cmd_enhance_voice)

    s3c = sub.add_parser("colab-snippet", help="Generate a safe copy-paste SCRIPT block for Colab Cell 3")
    s3c.add_argument("--script-file", required=True, help="Path to script.txt")
    s3c.add_argument("--out-name", default="cloned_voice.wav", help="Desired output .wav filename")
    s3c.add_argument("--output", required=True, help="Path to output JSON file")
    s3c.set_defaults(func=cmd_colab_snippet)

    s4 = sub.add_parser("tts-instant", help="Generate free neural voice narration via edge-tts")
    s4.add_argument("--script-file", required=True, help="Path to plain-text narration script")
    s4.add_argument("--voice", required=True, help="Edge neural voice ID (e.g. en-US-AndrewNeural, en-IN-PrabhatNeural)")
    s4.add_argument("--rate", required=True, help="Speech rate offset (e.g. +0%% or +5%%)")
    s4.add_argument("--fallback-offline", required=True, choices=["yes", "no"], help="Fallback to OS TTS if Edge TTS is unavailable")
    s4.add_argument("--output-mp3", required=True, help="Output MP3 path")
    s4.add_argument("--output", required=True, help="Path to output JSON file")
    s4.set_defaults(func=cmd_tts_instant)

    s5 = sub.add_parser("prep-audio", help="Transcribe, tighten pauses, and normalize audio")
    s5.add_argument("--input", required=True, help="Input audio or video file")
    s5.add_argument("--script-file", help="Optional exact script text for Whisper spelling accuracy")
    s5.add_argument("--video-dir", required=True, help="Target video folder (e.g. videos/my_reel)")
    s5.add_argument("--kit-root", required=True, help="Path to ytb-edit-kit repo")
    s5.add_argument("--output", required=True, help="Path to output JSON file")
    s5.set_defaults(func=cmd_prep_audio)

    s6 = sub.add_parser("scaffold-project", help="Scaffold HyperFrames project/ with fonts, audio, and entry HTML")
    s6.add_argument("--video-dir", required=True, help="Target video folder (must already have audio/voice_tight.wav)")
    s6.add_argument("--kit-root", required=True, help="Path to ytb-edit-kit repo")
    s6.add_argument("--format", required=True, choices=["16:9", "9:16"], help="Video aspect ratio")
    s6.add_argument("--duration", type=float, required=True, help="Minimum composition duration in seconds")
    s6.add_argument("--bg", required=True, help="Hex background color (e.g. #0B0E14)")
    s6.add_argument("--output", required=True, help="Path to output JSON file")
    s6.set_defaults(func=cmd_scaffold_project)

    s7 = sub.add_parser("captions", help="Generate SRT/ASS captions with keyword highlights")
    s7.add_argument("--words-json", required=True, help="Path to words_tight.json")
    s7.add_argument("--format", required=True, choices=["16:9", "9:16"], help="Target video aspect ratio")
    s7.add_argument("--max-chars", type=int, required=True, help="Max characters per caption line (26 for 9:16, 42 for 16:9)")
    s7.add_argument("--keywords", default="", help="Comma-separated words or phrases to highlight in accent color")
    s7.add_argument("--out-prefix", required=True, help="Output prefix path without extension")
    s7.add_argument("--kit-root", required=True, help="Path to ytb-edit-kit repo")
    s7.add_argument("--burn-input", help="Optional MP4 to burn ASS subtitles onto")
    s7.add_argument("--burn-output", help="Optional output path for burned-in MP4")
    s7.add_argument("--output", required=True, help="Path to output JSON file")
    s7.set_defaults(func=cmd_captions)

    s8 = sub.add_parser("burn-captions", help="Burn an existing ASS subtitle file onto an MP4")
    s8.add_argument("--ass-file", required=True, help="Path to .ass subtitle file")
    s8.add_argument("--input-mp4", required=True, help="Source MP4 path")
    s8.add_argument("--output-mp4", required=True, help="Captioned output MP4 path")
    s8.add_argument("--output", required=True, help="Path to output JSON file")
    s8.set_defaults(func=cmd_burn_captions)

    s9 = sub.add_parser("apply-cuts-to-video", help="Trim talking-head MP4 using cuts.json segments")
    s9.add_argument("--raw-video", required=True, help="Raw camera MP4 path")
    s9.add_argument("--cuts-json", required=True, help="Path to cuts.json from tighten.py")
    s9.add_argument("--output-mp4", required=True, help="Trimmed output MP4 path")
    s9.add_argument("--output", required=True, help="Path to output JSON file")
    s9.set_defaults(func=cmd_apply_cuts_to_video)

    s10 = sub.add_parser("final-check", help="Verify rendered MP4 word clarity and LUFS loudness")
    s10.add_argument("--video-dir", required=True, help="Target video folder")
    s10.add_argument("--render-mp4", required=True, help="Rendered MP4 path")
    s10.add_argument("--kit-root", required=True, help="Path to ytb-edit-kit repo")
    s10.add_argument("--output", required=True, help="Path to output JSON file")
    s10.set_defaults(func=cmd_final_check)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except RateLimitError as exc:
        print(f"Rate limit error: {exc}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as exc:
        msg = (exc.stderr or exc.stdout or str(exc)).strip()
        print(f"Command failed ({exc.returncode}): {msg}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
