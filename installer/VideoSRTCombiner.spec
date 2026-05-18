# PyInstaller spec — Video SRT Combiner (Windows / macOS / Linux)
# Build:  pyinstaller installer/VideoSRTCombiner.spec --clean --noconfirm
#
# Before building, run installer/get_ffmpeg.py to populate
# installer/build_ffmpeg/ with the platform's ffmpeg + ffprobe binaries.

import platform
from pathlib import Path

block_cipher = None
project_root = Path(SPECPATH).parent  # noqa: F821 (SPECPATH injected by PyInstaller)
ffmpeg_dir = project_root / "installer" / "build_ffmpeg"

IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
ffmpeg_name = "ffmpeg.exe" if IS_WIN else "ffmpeg"
ffprobe_name = "ffprobe.exe" if IS_WIN else "ffprobe"

binaries = []
for name in (ffmpeg_name, ffprobe_name):
    p = ffmpeg_dir / name
    if p.exists():
        binaries.append((str(p), "."))
    else:
        print(f"WARNING: {p} not found - bundled ffmpeg will be missing.")
        print(f"  Run: python installer/get_ffmpeg.py <platform> {ffmpeg_dir}")

a = Analysis(
    [str(project_root / "gui.py")],
    pathex=[str(project_root)],
    binaries=binaries,
    datas=[],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="VideoSRTCombiner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,             # GUI app, no console window
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="VideoSRTCombiner",
)

if IS_MAC:
    app = BUNDLE(
        coll,
        name="Video SRT Combiner.app",
        bundle_identifier="com.videosrtcombiner.app",
        info_plist={
            "CFBundleShortVersionString": "1.0.0",
            "CFBundleVersion": "1.0.0",
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "10.13",
        },
    )
