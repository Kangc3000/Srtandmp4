Video SRT Combiner — Windows
=============================

Burns SRT subtitles permanently into video files (mp4, avi, mkv, mov,
webm, etc.) with 10 caption style presets. FFmpeg is bundled — no
external dependencies.


INSTALLATION
------------
1. Double-click VideoSRTCombiner-Setup-1.0.0.exe
2. Click "More info" → "Run anyway" if SmartScreen warns (unsigned build)
3. Follow the wizard:
     - Choose install location (default: %LOCALAPPDATA%\Programs\...
       or Program Files if elevated)
     - Optional: tick "Create a desktop shortcut"
4. Click Finish. The app launches automatically.

Subsequent launches: Start Menu → "Video SRT Combiner".


USAGE
-----
1. Click "Browse..." next to "Video" — pick your .mp4/.avi/.mkv etc.
2. Click "Browse..." next to "SRT" — or it auto-fills if a .srt with
   the same base name lives next to the video.
3. Choose an output path (auto-suggested as <video>_subtitled.mp4).
4. Pick a caption style preset (10 available — see below).
5. Tweak font/size/color/position. Live preview on the right shows the
   exact result.
6. Click "Burn subtitles". Progress bar shows encoding progress.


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
- Auto-scales caption size to ANY video resolution (480p shorts to 4K)
- Aspect-ratio-aware: works correctly for both landscape and vertical
- Reads SRT files in UTF-8, GBK, Big5, Shift-JIS, etc.
- Preserves SRT <i>, <b>, <u> formatting tags
- Live preview using a real frame from your video


UNINSTALL
---------
Settings → Apps → "Video SRT Combiner" → Uninstall


TROUBLESHOOTING
---------------
"FFmpeg not found" — Click "Download FFmpeg" in the app (downloads
  ~100 MB from gyan.dev). FFmpeg should already be bundled; this
  appears only if the bundle was incomplete.

Caption looks too small/large in the preview — adjust "Size (% height)".
  The default 5% is suitable for most cases; TikTok-style captions
  typically use 6-8%.

App won't start — Right-click the Start Menu shortcut → Open file
  location → run VideoSRTCombiner.exe directly to see error messages.


VERSION: 1.0.0
