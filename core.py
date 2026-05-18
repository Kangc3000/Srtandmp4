"""Burn SRT subtitles into a video using a bundled ffmpeg binary.

Cross-platform (Windows / macOS / Linux). Generates a temporary ASS subtitle
file with PlayResX/PlayResY matching the input video, so font size and
margins remain in real pixels (no surprise 6.7x scaling from libass's
default PlayResY=288). All sizes are stored as percentages of video
dimensions, so a single preset works for 480p shorts through 4K masters.
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

# -------------------- platform detection --------------------

SYSTEM = platform.system()                       # 'Windows' / 'Darwin' / 'Linux'
IS_WINDOWS = SYSTEM == "Windows"
IS_MACOS = SYSTEM == "Darwin"
IS_LINUX = SYSTEM == "Linux"
EXE_SUFFIX = ".exe" if IS_WINDOWS else ""
FFMPEG_NAME = f"ffmpeg{EXE_SUFFIX}"
FFPROBE_NAME = f"ffprobe{EXE_SUFFIX}"

# -------------------- paths --------------------

# Where bundled resources live (read-only when frozen by PyInstaller).
if getattr(sys, "frozen", False):
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    APP_DIR = Path(sys.executable).resolve().parent
else:
    RESOURCE_DIR = Path(__file__).resolve().parent
    APP_DIR = RESOURCE_DIR

# Where downloaded ffmpeg + temp files go (writable, persistent across runs).
def _default_user_data_dir() -> Path:
    if IS_WINDOWS:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    elif IS_MACOS:
        base = str(Path.home() / "Library" / "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "VideoSRTCombiner"


USER_DATA_DIR = _default_user_data_dir()
USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

# Alias kept for backward compatibility with earlier code paths.
SCRIPT_DIR = RESOURCE_DIR


def _find_tool(name: str) -> Path:
    """Locate ffmpeg/ffprobe. Search order: bundled resources, next to the
    executable, then the user data dir. Returns the *intended* USER_DATA_DIR
    path if nowhere — callers can use it as a download target."""
    for d in (RESOURCE_DIR, APP_DIR, USER_DATA_DIR):
        p = d / name
        if p.exists():
            return p
    return USER_DATA_DIR / name


FFMPEG = _find_tool(FFMPEG_NAME)
FFPROBE = _find_tool(FFPROBE_NAME)


def ffmpeg_installed() -> bool:
    """True if both tools exist anywhere we know to look."""
    return _find_tool(FFMPEG_NAME).exists() and _find_tool(FFPROBE_NAME).exists()


def _refresh_tool_paths() -> None:
    global FFMPEG, FFPROBE
    FFMPEG = _find_tool(FFMPEG_NAME)
    FFPROBE = _find_tool(FFPROBE_NAME)


# -------------------- per-platform download URLs --------------------

_FFMPEG_URLS = {
    "Windows": "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
    "Darwin":  "https://evermeet.cx/ffmpeg/getrelease/zip",
    "Darwin_ffprobe": "https://evermeet.cx/ffmpeg/getrelease/ffprobe/zip",
    "Linux":   "https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz",
}
FFMPEG_DOWNLOAD_URL = _FFMPEG_URLS.get(SYSTEM, _FFMPEG_URLS["Windows"])

FFMPEG_HELP = (
    "Download a static FFmpeg build for your OS:\n"
    "  Windows: https://www.gyan.dev/ffmpeg/builds/  (release essentials zip)\n"
    "  macOS:   https://evermeet.cx/ffmpeg/  (ffmpeg + ffprobe)\n"
    "  Linux:   https://johnvansickle.com/ffmpeg/  (release amd64 static)\n"
    f"Place {FFMPEG_NAME} and {FFPROBE_NAME} into:\n"
    f"  {USER_DATA_DIR}\n"
    "Or use the 'Download FFmpeg' button in the GUI to install automatically."
)


# -------------------- presets --------------------

# Style presets.
#   primary/outline/back: "#RRGGBB"
#   back_alpha: "00" = opaque, "80" = ~50% transparent, "FF" = fully transparent
#   border_style: 1 = outline+shadow, 3 = opaque box (BackColour fill)
#   outline_pct / shadow_pct: thickness as % of video height (auto-scales)
PRESETS: dict[str, dict] = {
    "classic": {
        "_label": "Classic — white with thin black outline",
        "fontname": "Arial",
        "bold": False, "italic": False,
        "primary": "#FFFFFF", "outline": "#000000",
        "back": "#000000", "back_alpha": "00",
        "border_style": 1, "outline_pct": 0.25, "shadow_pct": 0.0,
    },
    "tiktok": {
        "_label": "TikTok bold — white with thick black outline",
        "fontname": "Arial",
        "bold": True, "italic": False,
        "primary": "#FFFFFF", "outline": "#000000",
        "back": "#000000", "back_alpha": "00",
        "border_style": 1, "outline_pct": 0.6, "shadow_pct": 0.0,
    },
    "karaoke": {
        "_label": "Karaoke yellow — bold yellow with outline",
        "fontname": "Arial",
        "bold": True, "italic": False,
        "primary": "#FFFF00", "outline": "#000000",
        "back": "#000000", "back_alpha": "00",
        "border_style": 1, "outline_pct": 0.45, "shadow_pct": 0.0,
    },
    "shadow": {
        "_label": "Drop shadow — white with soft shadow",
        "fontname": "Arial",
        "bold": False, "italic": False,
        "primary": "#FFFFFF", "outline": "#000000",
        "back": "#000000", "back_alpha": "00",
        "border_style": 1, "outline_pct": 0.1, "shadow_pct": 0.4,
    },
    "box": {
        "_label": "Box — text on semi-transparent dark box",
        "fontname": "Arial",
        "bold": False, "italic": False,
        "primary": "#FFFFFF", "outline": "#000000",
        "back": "#000000", "back_alpha": "80",
        "border_style": 3, "outline_pct": 0.5, "shadow_pct": 0.0,
    },
    "cinema": {
        "_label": "Cinema — italic with soft shadow",
        "fontname": "Arial",
        "bold": False, "italic": True,
        "primary": "#F0F0F0", "outline": "#000000",
        "back": "#000000", "back_alpha": "00",
        "border_style": 1, "outline_pct": 0.15, "shadow_pct": 0.3,
    },
    "highlight": {
        "_label": "Highlight — black text on yellow box",
        "fontname": "Arial",
        "bold": True, "italic": False,
        "primary": "#000000", "outline": "#000000",
        "back": "#FFEB3B", "back_alpha": "00",
        "border_style": 3, "outline_pct": 0.4, "shadow_pct": 0.0,
    },
    "neon": {
        "_label": "Neon — cyan with bright blue glow",
        "fontname": "Arial",
        "bold": True, "italic": False,
        "primary": "#00FFFF", "outline": "#0066FF",
        "back": "#000000", "back_alpha": "00",
        "border_style": 1, "outline_pct": 0.5, "shadow_pct": 0.0,
    },
    "anime": {
        "_label": "Anime fansub — yellow with blue outline",
        "fontname": "Arial",
        "bold": True, "italic": False,
        "primary": "#FFFF00", "outline": "#0033AA",
        "back": "#000000", "back_alpha": "00",
        "border_style": 1, "outline_pct": 0.4, "shadow_pct": 0.0,
    },
    "red_alert": {
        "_label": "Red alert — bold red with white outline",
        "fontname": "Arial",
        "bold": True, "italic": False,
        "primary": "#FF1744", "outline": "#FFFFFF",
        "back": "#000000", "back_alpha": "00",
        "border_style": 1, "outline_pct": 0.4, "shadow_pct": 0.0,
    },
}


@dataclass
class BurnConfig:
    video_path: Path
    srt_path: Path
    output_path: Path
    preset: str = "classic"
    font_name: Optional[str] = None
    font_size_pct: float = 5.0
    primary_color: Optional[str] = None
    outline_color: Optional[str] = None
    bold: Optional[bool] = None
    margin_h_pct: float = 5.0
    margin_v_pct: float = 5.0
    alignment: int = 2
    crf: int = 20
    preset_x264: str = "medium"


# -------------------- tool checks / probe --------------------

def check_tools() -> None:
    _refresh_tool_paths()
    if not FFMPEG.exists() or not FFPROBE.exists():
        missing = [n for n, p in ((FFMPEG_NAME, FFMPEG), (FFPROBE_NAME, FFPROBE))
                   if not p.exists()]
        raise FileNotFoundError(
            f"Missing: {', '.join(missing)}\n{FFMPEG_HELP}"
        )


def _no_console_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if IS_WINDOWS else 0


def probe_video(video_path: Path) -> tuple[int, int, float]:
    """Return (width, height, duration_seconds)."""
    out = subprocess.run(
        [
            str(FFPROBE), "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height:format=duration",
            "-of", "json",
            str(video_path),
        ],
        capture_output=True, text=True, check=True,
        creationflags=_no_console_flags(),
    )
    data = json.loads(out.stdout)
    s = data["streams"][0]
    duration = float(data.get("format", {}).get("duration", 0) or 0)
    return int(s["width"]), int(s["height"]), duration


# -------------------- color helpers --------------------

def hex_to_ass(hex_color: str, alpha_hex: str = "00") -> str:
    """Convert '#RRGGBB' to ASS '&HAABBGGRR' (BGR, alpha 00=opaque, FF=transparent)."""
    h = hex_color.lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha_hex}{b}{g}{r}".upper()


# -------------------- SRT parsing --------------------

_SRT_ENCODINGS = ("utf-8-sig", "utf-8", "gbk", "big5",
                  "shift_jis", "euc-kr", "cp1252", "latin-1")

_TIMING_RE = re.compile(
    r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)"
)


def _read_srt_text(srt_path: Path) -> str:
    for enc in _SRT_ENCODINGS:
        try:
            return srt_path.read_text(encoding=enc)
        except (UnicodeDecodeError, OSError):
            continue
    raise ValueError(f"Could not decode SRT file: {srt_path}")


def _srt_time_to_ass(h: int, m: int, s: int, ms: int) -> str:
    return f"{h}:{m:02d}:{s:02d}.{ms // 10:02d}"


def _convert_inline_tags(text: str) -> str:
    text = re.sub(r"<\s*i\s*>", r"{\\i1}", text, flags=re.IGNORECASE)
    text = re.sub(r"<\s*/\s*i\s*>", r"{\\i0}", text, flags=re.IGNORECASE)
    text = re.sub(r"<\s*b\s*>", r"{\\b1}", text, flags=re.IGNORECASE)
    text = re.sub(r"<\s*/\s*b\s*>", r"{\\b0}", text, flags=re.IGNORECASE)
    text = re.sub(r"<\s*u\s*>", r"{\\u1}", text, flags=re.IGNORECASE)
    text = re.sub(r"<\s*/\s*u\s*>", r"{\\u0}", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return text


def _parse_srt_events(srt_text: str) -> list[tuple[str, str, str]]:
    events: list[tuple[str, str, str]] = []
    for block in re.split(r"\r?\n\r?\n", srt_text.strip()):
        lines = [ln.rstrip() for ln in block.strip().split("\n") if ln.strip()]
        if len(lines) < 2:
            continue
        timing_idx = 1 if lines[0].strip().isdigit() else 0
        if timing_idx >= len(lines):
            continue
        m = _TIMING_RE.match(lines[timing_idx].strip())
        if not m:
            continue
        sh, sm, ss, sms = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        eh, em, es, ems = int(m.group(5)), int(m.group(6)), int(m.group(7)), int(m.group(8))
        start = _srt_time_to_ass(sh, sm, ss, sms)
        end = _srt_time_to_ass(eh, em, es, ems)
        text = "\\N".join(lines[timing_idx + 1:])
        text = _convert_inline_tags(text)
        if text:
            events.append((start, end, text))
    return events


def read_first_subtitle(srt_path: Path) -> Optional[str]:
    try:
        raw = _read_srt_text(srt_path)
    except (ValueError, OSError):
        return None
    events = _parse_srt_events(raw)
    if not events:
        return None
    return events[0][2].replace("\\N", "\n")


# -------------------- ASS generation --------------------

ASS_STYLE_FORMAT = (
    "Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
    "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, "
    "Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, "
    "MarginV, Encoding"
)
ASS_EVENT_FORMAT = (
    "Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
)


def build_ass(cfg: BurnConfig, video_w: int, video_h: int) -> str:
    if cfg.preset not in PRESETS:
        raise ValueError(f"Unknown preset: {cfg.preset!r}")
    p = PRESETS[cfg.preset]

    primary_hex = cfg.primary_color or p["primary"]
    outline_hex = cfg.outline_color or p["outline"]
    back_hex = p["back"]
    back_alpha = p.get("back_alpha", "00")
    bold = cfg.bold if cfg.bold is not None else p.get("bold", False)
    italic = p.get("italic", False)
    fontname = cfg.font_name or p.get("fontname", "Arial")
    border_style = int(p.get("border_style", 1))

    fontsize = max(8, round(video_h * cfg.font_size_pct / 100.0))
    margin_l = max(0, round(video_w * cfg.margin_h_pct / 100.0))
    margin_r = margin_l
    margin_v = max(0, round(video_h * cfg.margin_v_pct / 100.0))
    outline_px = max(0, round(video_h * float(p.get("outline_pct", 0)) / 100.0))
    shadow_px = max(0, round(video_h * float(p.get("shadow_pct", 0)) / 100.0))

    srt_text = _read_srt_text(cfg.srt_path)
    events = _parse_srt_events(srt_text)
    if not events:
        raise ValueError(f"No subtitle events found in {cfg.srt_path}")

    style_fields = [
        "Default", fontname, str(fontsize),
        hex_to_ass(primary_hex),
        "&H000000FF",
        hex_to_ass(outline_hex),
        hex_to_ass(back_hex, back_alpha),
        "1" if bold else "0",
        "1" if italic else "0",
        "0", "0",
        "100", "100",
        "0", "0",
        str(border_style),
        str(outline_px), str(shadow_px),
        str(cfg.alignment),
        str(margin_l), str(margin_r), str(margin_v),
        "1",
    ]

    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {video_w}\n"
        f"PlayResY: {video_h}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n"
        "YCbCr Matrix: TV.709\n"
        "\n"
        "[V4+ Styles]\n"
        f"Format: {ASS_STYLE_FORMAT}\n"
        f"Style: {','.join(style_fields)}\n"
        "\n"
        "[Events]\n"
        f"Format: {ASS_EVENT_FORMAT}\n"
    )
    body = "\n".join(
        f"Dialogue: 0,{start},{end},Default,,0,0,0,,{text}"
        for start, end, text in events
    )
    return header + body + "\n"


# -------------------- burn --------------------

def burn(cfg: BurnConfig,
         progress_cb: Optional[Callable[[Optional[int], str], None]] = None) -> Path:
    """Burn subtitles into the output video.

    progress_cb(pct_or_None, ffmpeg_line) is called as encoding progresses.
    """
    check_tools()
    if not cfg.video_path.exists():
        raise FileNotFoundError(f"Video not found: {cfg.video_path}")
    if not cfg.srt_path.exists():
        raise FileNotFoundError(f"SRT not found: {cfg.srt_path}")
    cfg.output_path.parent.mkdir(parents=True, exist_ok=True)

    video_w, video_h, duration = probe_video(cfg.video_path)
    ass_text = build_ass(cfg, video_w, video_h)

    # Write the ASS into a writable working dir (USER_DATA_DIR is always
    # writable; the install dir may not be when running from Program Files).
    work_dir = USER_DATA_DIR
    work_dir.mkdir(parents=True, exist_ok=True)
    ass_path = work_dir / f"_subburn_{os.getpid()}.ass"
    ass_path.write_text(ass_text, encoding="utf-8")

    try:
        vf = f"ass='{ass_path.name}'"
        cmd = [
            str(FFMPEG), "-y",
            "-i", str(cfg.video_path.resolve()),
            "-vf", vf,
            "-c:a", "copy",
            "-c:v", "libx264",
            "-preset", cfg.preset_x264,
            "-crf", str(cfg.crf),
            "-movflags", "+faststart",
            str(cfg.output_path.resolve()),
        ]

        proc = subprocess.Popen(
            cmd,
            cwd=str(work_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True,
            creationflags=_no_console_flags(),
        )

        time_re = re.compile(r"time=(\d+):(\d+):([\d.]+)")
        tail: list[str] = []
        last_pct = -1
        assert proc.stdout is not None
        for line in proc.stdout:
            tail.append(line)
            if len(tail) > 40:
                tail.pop(0)
            if progress_cb:
                pct: Optional[int] = None
                if duration > 0:
                    m = time_re.search(line)
                    if m:
                        cur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                        pct = min(100, int(100 * cur / duration))
                if pct != last_pct or pct is None:
                    progress_cb(pct, line.rstrip())
                    if pct is not None:
                        last_pct = pct

        proc.wait()
        if proc.returncode != 0:
            raise RuntimeError(
                f"ffmpeg failed (exit {proc.returncode}).\n--- tail ---\n"
                + "".join(tail)
            )
    finally:
        if ass_path.exists():
            try:
                ass_path.unlink()
            except OSError:
                pass

    if progress_cb:
        progress_cb(100, "done")
    return cfg.output_path


# -------------------- FFmpeg auto-download (per-platform) --------------------

def _download_with_progress(url: str, dest: Path,
                            progress_cb: Optional[Callable[[str, Optional[int]], None]],
                            stage: str = "download") -> None:
    def report(blocknum: int, blocksize: int, totalsize: int) -> None:
        if progress_cb and totalsize > 0:
            pct = min(100, int(100 * blocknum * blocksize / totalsize))
            progress_cb(stage, pct)
    if progress_cb:
        progress_cb(stage, 0)
    urllib.request.urlretrieve(url, str(dest), reporthook=report)


def _extract_from_zip(zip_path: Path, dest_dir: Path,
                      wanted: dict[str, str], strip_path: bool = True) -> None:
    """Extract specific files from a zip. `wanted` maps {dest_basename: substring_to_match}."""
    found: dict[str, Optional[str]] = {k: None for k in wanted}
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            lower = name.lower().replace("\\", "/")
            for basename, needle in wanted.items():
                if found[basename] is None and lower.endswith(needle):
                    found[basename] = name
        missing = [k for k, v in found.items() if v is None]
        if missing:
            raise RuntimeError(
                f"Archive missing: {', '.join(missing)} (URL may have changed)."
            )
        for basename, member in found.items():
            assert member is not None
            dest = dest_dir / basename
            with zf.open(member) as src, open(dest, "wb") as dst:
                shutil.copyfileobj(src, dst)


def _extract_from_tarxz(tar_path: Path, dest_dir: Path,
                        wanted: dict[str, str]) -> None:
    """Extract specific files from a tar.xz. `wanted` maps {dest_basename: substring_to_match}."""
    found: dict[str, Optional[str]] = {k: None for k in wanted}
    with tarfile.open(tar_path, "r:xz") as tf:
        for member in tf.getmembers():
            lower = member.name.lower().replace("\\", "/")
            for basename, needle in wanted.items():
                if found[basename] is None and lower.endswith(needle) and member.isfile():
                    found[basename] = member.name
        missing = [k for k, v in found.items() if v is None]
        if missing:
            raise RuntimeError(
                f"Archive missing: {', '.join(missing)} (URL may have changed)."
            )
        for basename, member_name in found.items():
            assert member_name is not None
            src = tf.extractfile(member_name)
            if src is None:
                raise RuntimeError(f"Could not read {member_name} from archive")
            with src, open(dest_dir / basename, "wb") as dst:
                shutil.copyfileobj(src, dst)


def download_ffmpeg(progress_cb: Optional[Callable[[str, Optional[int]], None]] = None) -> None:
    """Download ffmpeg + ffprobe for the current platform into USER_DATA_DIR.

    progress_cb(stage, percent) — stage is 'download', 'extract', 'done', or
    'download (1/2)' / 'download (2/2)' for macOS's two-step download.
    """
    USER_DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp(prefix="vsc_ffmpeg_"))
    try:
        if IS_WINDOWS:
            archive = tmpdir / "ffmpeg.zip"
            _download_with_progress(_FFMPEG_URLS["Windows"], archive, progress_cb, "download")
            if progress_cb:
                progress_cb("extract", 0)
            _extract_from_zip(archive, USER_DATA_DIR, {
                "ffmpeg.exe":  "/bin/ffmpeg.exe",
                "ffprobe.exe": "/bin/ffprobe.exe",
            })

        elif IS_MACOS:
            ffmpeg_zip = tmpdir / "ffmpeg.zip"
            ffprobe_zip = tmpdir / "ffprobe.zip"
            _download_with_progress(_FFMPEG_URLS["Darwin"], ffmpeg_zip, progress_cb, "download (1/2)")
            _download_with_progress(_FFMPEG_URLS["Darwin_ffprobe"], ffprobe_zip, progress_cb, "download (2/2)")
            if progress_cb:
                progress_cb("extract", 0)
            _extract_from_zip(ffmpeg_zip, USER_DATA_DIR, {"ffmpeg": "ffmpeg"})
            _extract_from_zip(ffprobe_zip, USER_DATA_DIR, {"ffprobe": "ffprobe"})
            (USER_DATA_DIR / "ffmpeg").chmod(0o755)
            (USER_DATA_DIR / "ffprobe").chmod(0o755)

        elif IS_LINUX:
            archive = tmpdir / "ffmpeg.tar.xz"
            _download_with_progress(_FFMPEG_URLS["Linux"], archive, progress_cb, "download")
            if progress_cb:
                progress_cb("extract", 0)
            _extract_from_tarxz(archive, USER_DATA_DIR, {
                "ffmpeg":  "/ffmpeg",
                "ffprobe": "/ffprobe",
            })
            (USER_DATA_DIR / "ffmpeg").chmod(0o755)
            (USER_DATA_DIR / "ffprobe").chmod(0o755)

        else:
            raise RuntimeError(f"Unsupported platform: {SYSTEM}")

        _refresh_tool_paths()
        if progress_cb:
            progress_cb("done", 100)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


# -------------------- preview helpers --------------------

def extract_preview_frame(video_path: Path, output_png: Path,
                          max_width: int = 380, max_height: int = 360,
                          time_sec: float = 1.0) -> None:
    if not FFMPEG.exists():
        raise FileNotFoundError(f"{FFMPEG_NAME} required for preview")
    vf = (
        f"scale='if(gt(a,{max_width}/{max_height}),{max_width},-2)':"
        f"'if(gt(a,{max_width}/{max_height}),-2,{max_height})'"
    )
    cmd = [
        str(FFMPEG), "-y",
        "-ss", str(time_sec),
        "-i", str(video_path),
        "-frames:v", "1",
        "-vf", vf,
        "-update", "1",
        "-f", "image2",
        str(output_png),
    ]
    subprocess.run(
        cmd, check=True, capture_output=True,
        creationflags=_no_console_flags(),
    )
