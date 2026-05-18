Video SRT Combiner — Linux
===========================

Burns SRT subtitles permanently into video files with 10 caption style
presets. FFmpeg is bundled in the AppImage — no external dependencies.


INSTALLATION
------------
1. Make the AppImage executable:
     chmod +x VideoSRTCombiner-1.0.0-x86_64.AppImage
2. Double-click to launch, or run from terminal:
     ./VideoSRTCombiner-1.0.0-x86_64.AppImage

The AppImage is self-contained — no install step. You can move it
anywhere (e.g. ~/Applications/) and create a desktop shortcut if you
want.

DESKTOP INTEGRATION (optional)
------------------------------
Install AppImageLauncher (https://github.com/TheAssassin/AppImageLauncher)
for automatic Start Menu integration, or manually create a .desktop file
in ~/.local/share/applications/.


USAGE
-----
1. Click "Browse..." next to "Video" — pick your .mp4/.avi/.mkv etc.
2. Click "Browse..." next to "SRT" (auto-detected if next to video)
3. Choose output path
4. Pick a caption style preset
5. Tweak font/size/color/position. Live preview on the right.
6. Click "Burn subtitles".


CAPTION PRESETS
---------------
  classic     White text, thin black outline (default)
  tiktok      Bold white, thick black outline (Shorts style)
  karaoke     Bold yellow, thick black outline
  shadow      White with soft drop shadow
  box         Text on semi-transparent dark box
  cinema      Italic with subtle shadow
  highlight   Black text on yellow background
  neon        Cyan with bright blue glow
  anime       Yellow with thick blue outline (fansub style)
  red_alert   Bold red with white outline


REQUIREMENTS
------------
- glibc 2.27+ (Ubuntu 18.04+, Debian 10+, Fedora 30+, etc.)
- libfuse2 (for AppImage):  sudo apt install libfuse2
  (Ubuntu 22.04+ may need this explicitly.)
- x86_64 architecture (ARM64 not yet supported)


UNINSTALL
---------
Delete the .AppImage file. User data is in:
    ~/.local/share/VideoSRTCombiner/
Remove with: rm -rf ~/.local/share/VideoSRTCombiner


TROUBLESHOOTING
---------------
"AppImage requires FUSE" — sudo apt install libfuse2
  (Or extract & run without FUSE:
     ./VideoSRTCombiner.AppImage --appimage-extract
     ./squashfs-root/AppRun)

Missing fonts (CJK / emoji) — Install system font packages:
     sudo apt install fonts-noto-cjk fonts-noto-color-emoji

Caption looks wrong — check that the font selected in the GUI is
  installed system-wide. "Arial" maps to Liberation Sans on most
  distros; switch to "DejaVu Sans" or "Noto Sans" for better support.


VERSION: 1.0.0
