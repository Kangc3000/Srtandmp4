"""CLI for burning SRT subtitles into a video.

Examples:
    python cli.py video.mp4 video.srt
    python cli.py video.mp4 video.srt -o out.mp4 --preset box --size 6
    python cli.py video.mp4 video.srt --preset classic --color #FFEB3B --bold
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from core import PRESETS, BurnConfig, burn


def main() -> int:
    p = argparse.ArgumentParser(
        description="Burn SRT subtitles into a video (hardcoded captions).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("video", type=Path, help="Input video (mp4, avi, mkv, mov, ...)")
    p.add_argument("srt", type=Path, help="Input SRT subtitle file")
    p.add_argument("-o", "--output", type=Path, default=None,
                   help="Output path (default: <video>_subtitled.mp4)")

    p.add_argument("--preset", choices=list(PRESETS.keys()), default="classic",
                   help="Caption style preset: "
                        + ", ".join(f"{k} ({v['_label']})" for k, v in PRESETS.items()))
    p.add_argument("--font", default=None, help="Font name (e.g. Arial, 'Microsoft YaHei')")
    p.add_argument("--size", type=float, default=5.0,
                   help="Font size as percent of video height")
    p.add_argument("--color", default=None, help="Text color hex, e.g. #FFFFFF")
    p.add_argument("--outline", default=None, help="Outline color hex, e.g. #000000")
    p.add_argument("--bold", action="store_true", help="Bold text")
    p.add_argument("--margin-h", type=float, default=5.0,
                   help="Horizontal margin as percent of video width")
    p.add_argument("--margin-v", type=float, default=5.0,
                   help="Vertical margin as percent of video height")
    p.add_argument("--align", type=int, default=2, choices=[1, 2, 3, 4, 5, 6, 7, 8, 9],
                   help="ASS numpad alignment (2=bottom-center)")
    p.add_argument("--crf", type=int, default=20, help="x264 quality (lower = better)")
    p.add_argument("--x264-preset", default="medium",
                   choices=["ultrafast", "superfast", "veryfast", "faster", "fast",
                            "medium", "slow", "slower", "veryslow"],
                   help="x264 encoding speed/quality tradeoff")
    args = p.parse_args()

    out = args.output or args.video.with_name(args.video.stem + "_subtitled.mp4")

    cfg = BurnConfig(
        video_path=args.video,
        srt_path=args.srt,
        output_path=out,
        preset=args.preset,
        font_name=args.font,
        font_size_pct=args.size,
        primary_color=args.color,
        outline_color=args.outline,
        bold=args.bold or None,
        margin_h_pct=args.margin_h,
        margin_v_pct=args.margin_v,
        alignment=args.align,
        crf=args.crf,
        preset_x264=args.x264_preset,
    )

    def cb(pct, _line):
        if pct is not None:
            print(f"\r[{pct:3d}%] burning subtitles...", end="", flush=True)

    try:
        burn(cfg, progress_cb=cb)
    except Exception as e:
        print(f"\nError: {e}", file=sys.stderr)
        return 1
    print(f"\nDone -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
