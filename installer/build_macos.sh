#!/usr/bin/env bash
# Build macOS .dmg installer for Video SRT Combiner.
# Run from anywhere; this script cd's to the project root first.

set -euo pipefail

cd "$(dirname "$0")/.."
echo "Project root: $(pwd)"

PY="${PYTHON:-python3}"

echo
echo "=== [1/4] Downloading FFmpeg ==="
"$PY" installer/get_ffmpeg.py macos installer/build_ffmpeg

echo
echo "=== [2/4] Installing PyInstaller (if missing) ==="
"$PY" -m pip install --quiet --upgrade pyinstaller

echo
echo "=== [3/4] Building .app with PyInstaller ==="
"$PY" -m PyInstaller installer/VideoSRTCombiner.spec --clean --noconfirm
APP_PATH="dist/Video SRT Combiner.app"
if [ ! -d "$APP_PATH" ]; then
    echo "PyInstaller did not produce expected .app bundle: $APP_PATH"
    exit 1
fi
# Ensure bundled ffmpeg is executable inside the .app
chmod +x "$APP_PATH/Contents/MacOS/"* 2>/dev/null || true
chmod +x "$APP_PATH/Contents/Frameworks/"ffmpeg* 2>/dev/null || true
chmod +x "$APP_PATH/Contents/Resources/"ffmpeg* 2>/dev/null || true

echo
echo "=== [4/4] Packaging into .dmg ==="
DMG_OUT="dist/VideoSRTCombiner-1.0.0.dmg"
STAGING="dist/dmg_staging"
rm -rf "$STAGING" "$DMG_OUT"
mkdir -p "$STAGING"
cp -R "$APP_PATH" "$STAGING/"
cp README_macOS.txt "$STAGING/README.txt" 2>/dev/null || true
# Convenience symlink to /Applications so the user can drag to install
ln -s /Applications "$STAGING/Applications"

hdiutil create \
    -volname "Video SRT Combiner" \
    -srcfolder "$STAGING" \
    -ov -format UDZO \
    "$DMG_OUT"
rm -rf "$STAGING"

echo
echo "=== DONE ==="
echo "DMG: $(pwd)/$DMG_OUT"
