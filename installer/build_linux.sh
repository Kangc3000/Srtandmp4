#!/usr/bin/env bash
# Build Linux AppImage for Video SRT Combiner.
# Run from anywhere; this script cd's to the project root first.

set -euo pipefail

cd "$(dirname "$0")/.."
echo "Project root: $(pwd)"

PY="${PYTHON:-python3}"

echo
echo "=== [1/5] Downloading FFmpeg ==="
"$PY" installer/get_ffmpeg.py linux installer/build_ffmpeg

echo
echo "=== [2/5] Installing PyInstaller (if missing) ==="
"$PY" -m pip install --quiet --upgrade pyinstaller

echo
echo "=== [3/5] Building binary with PyInstaller ==="
"$PY" -m PyInstaller installer/VideoSRTCombiner.spec --clean --noconfirm
if [ ! -x "dist/VideoSRTCombiner/VideoSRTCombiner" ]; then
    echo "PyInstaller did not produce expected binary."
    exit 1
fi

echo
echo "=== [4/5] Assembling AppDir ==="
APPDIR="dist/VideoSRTCombiner.AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin"
cp -r dist/VideoSRTCombiner/. "$APPDIR/usr/bin/"

# AppRun (entrypoint)
cp installer/linux_appdir/AppRun "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"

# .desktop file (required at AppDir root)
cp installer/linux_appdir/VideoSRTCombiner.desktop "$APPDIR/VideoSRTCombiner.desktop"

# Icon (required by appimagetool). Generate a simple solid-color PNG if none.
ICON="$APPDIR/VideoSRTCombiner.png"
if [ -f installer/linux_appdir/VideoSRTCombiner.png ]; then
    cp installer/linux_appdir/VideoSRTCombiner.png "$ICON"
else
    "$PY" - <<'PYEOF'
import struct, zlib
W = H = 256
color = (32, 96, 200)
raw = b''.join(b'\x00' + bytes(color) * W for _ in range(H))
def chunk(t, d):
    return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
with open('dist/VideoSRTCombiner.AppDir/VideoSRTCombiner.png', 'wb') as f:
    f.write(b'\x89PNG\r\n\x1a\n')
    f.write(chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)))
    f.write(chunk(b'IDAT', zlib.compress(raw)))
    f.write(chunk(b'IEND', b''))
print("Generated placeholder icon.")
PYEOF
fi

echo
echo "=== [5/5] Building AppImage with appimagetool ==="
APPIMAGE_TOOL="installer/build_ffmpeg/appimagetool-x86_64.AppImage"
if [ ! -x "$APPIMAGE_TOOL" ]; then
    wget -q -O "$APPIMAGE_TOOL" \
        "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
    chmod +x "$APPIMAGE_TOOL"
fi

OUT="dist/VideoSRTCombiner-1.0.0-x86_64.AppImage"
rm -f "$OUT"
ARCH=x86_64 "$APPIMAGE_TOOL" "$APPDIR" "$OUT"

echo
echo "=== DONE ==="
echo "AppImage: $(pwd)/$OUT"
