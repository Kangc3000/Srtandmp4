Video SRT Combiner — macOS
===========================

Burns SRT subtitles permanently into video files with 10 caption style
presets. FFmpeg is bundled inside the .app — no external dependencies.


INSTALLATION
------------
1. Double-click VideoSRTCombiner-1.0.0.dmg
2. Drag "Video SRT Combiner.app" onto the Applications folder
3. Eject the disk image

First launch:
  - macOS will say "Video SRT Combiner can't be opened because Apple
    cannot check it for malicious software" (this build isn't notarized).
  - Right-click the app in Applications → "Open" → "Open" in the dialog.
  - macOS remembers this for future launches.

Alternative if Gatekeeper blocks it entirely:
    xattr -dr com.apple.quarantine "/Applications/Video SRT Combiner.app"


USAGE
-----
1. Click "Browse..." next to "Video" — pick your .mp4/.avi/.mkv etc.
2. Click "Browse..." next to "SRT" (auto-detected if next to the video)
3. Choose output path (auto-suggested as <video>_subtitled.mp4)
4. Pick a caption style preset (10 available — see below)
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


KEY FEATURES
------------
- Auto-scales caption size to ANY video resolution (480p to 4K)
- Aspect-ratio-aware (landscape and vertical Shorts)
- Reads SRT in UTF-8, GBK, Big5, Shift-JIS, etc.
- Preserves SRT <i>, <b>, <u> formatting
- Live preview using a real frame from your video


REQUIREMENTS
------------
- macOS 10.13 (High Sierra) or later
- Intel or Apple Silicon (bundled FFmpeg is x86_64, runs via Rosetta
  on Apple Silicon)


UNINSTALL
---------
Drag "Video SRT Combiner.app" from Applications to Trash.
User data: rm -rf ~/Library/Application\ Support/VideoSRTCombiner


TROUBLESHOOTING
---------------
"Damaged" / "can't be opened" — Run this in Terminal:
    xattr -dr com.apple.quarantine "/Applications/Video SRT Combiner.app"

Apple Silicon performance — FFmpeg runs via Rosetta. If you have many
  videos to process, install Rosetta (you'll be prompted the first time).


VERSION: 1.0.0
