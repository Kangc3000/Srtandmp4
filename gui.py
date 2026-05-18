"""Tkinter GUI for burning SRT subtitles into a video.

Two-column layout: controls on the left, live caption preview on the right.
When ffmpeg.exe is missing, the action button becomes "Download FFmpeg" so
the user can install it without leaving the app. Preview proportions match
the actual ffmpeg output (font/outline/shadow all expressed as % of video
height, applied identically in preview and burn).
"""
from __future__ import annotations

import os
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk

from core import (
    FFMPEG_HELP,
    PRESETS,
    BurnConfig,
    burn,
    download_ffmpeg,
    extract_preview_frame,
    ffmpeg_installed,
    read_first_subtitle,
)


PRESET_ITEMS = [(k, v["_label"]) for k, v in PRESETS.items()]
POSITION_ITEMS = [
    ("Bottom center", 2),
    ("Bottom left", 1),
    ("Bottom right", 3),
    ("Middle center", 5),
    ("Top center", 8),
]
ALIGN_TO_ANCHOR = {
    1: "sw", 2: "s", 3: "se",
    4: "w", 5: "center", 6: "e",
    7: "nw", 8: "n", 9: "ne",
}
SAMPLE_TEXT = "Sample caption text\nLine two for layout"

PREVIEW_W = 400
PREVIEW_H = 360


def is_ffmpeg_installed() -> bool:
    return ffmpeg_installed()


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Video + SRT Combiner")
        self.geometry("1040x640")
        self.resizable(False, False)

        # Inputs
        self.var_video = tk.StringVar()
        self.var_srt = tk.StringVar()
        self.var_output = tk.StringVar()

        # Style
        first_key = PRESET_ITEMS[0][0]
        self.var_preset_label = tk.StringVar(value=PRESET_ITEMS[0][1])
        self.var_font = tk.StringVar(value="Arial")
        self.var_size = tk.DoubleVar(value=5.0)
        self.var_color = tk.StringVar(value="")
        self.var_outline = tk.StringVar(value="")
        self.var_bold = tk.BooleanVar(value=bool(PRESETS[first_key].get("bold", False)))
        self.var_margin_h = tk.DoubleVar(value=5.0)
        self.var_margin_v = tk.DoubleVar(value=5.0)
        self.var_position_label = tk.StringVar(value=POSITION_ITEMS[0][0])

        # Run state
        self.var_progress = tk.DoubleVar(value=0)
        self.var_status = tk.StringVar(value="Ready.")
        self.is_running = False

        # Preview state
        self.preview_img: tk.PhotoImage | None = None
        self.preview_text: str = SAMPLE_TEXT
        self.preview_video_path: Path | None = None
        self.preview_frame_path = (
            Path(tempfile.gettempdir()) / f"_subburn_preview_{os.getpid()}.png"
        )

        # Traces
        for v in (self.var_video, self.var_srt, self.var_output):
            v.trace_add("write", lambda *_: self._on_paths_changed())
        for v in (self.var_font, self.var_size, self.var_color, self.var_outline,
                  self.var_bold, self.var_margin_h, self.var_margin_v,
                  self.var_position_label):
            v.trace_add("write", lambda *_: self._safe_redraw())
        self.var_preset_label.trace_add("write", lambda *_: self._on_preset_changed())

        self._build()
        self._refresh_ffmpeg_state()
        self._safe_redraw()

    # ---------------- layout ----------------

    def _build(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)

        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="nsew", padx=(10, 6), pady=10)
        right = ttk.Frame(self)
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 10), pady=10)
        bottom = ttk.Frame(self)
        bottom.grid(row=1, column=0, columnspan=2, sticky="ew", padx=10, pady=(0, 6))
        ttk.Label(self, textvariable=self.var_status, anchor="w",
                  relief="sunken", padding=4
                  ).grid(row=2, column=0, columnspan=2, sticky="ew",
                         padx=10, pady=(0, 10))

        self._build_files(left)
        self._build_style(left)
        self._build_preview(right)
        self._build_run(bottom)

    def _build_files(self, parent: tk.Widget) -> None:
        pad = {"padx": 6, "pady": 4}
        f = ttk.LabelFrame(parent, text="Files")
        f.pack(fill="x")

        ttk.Label(f, text="Video:").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.var_video, width=46
                  ).grid(row=0, column=1, **pad)
        ttk.Button(f, text="Browse...", command=self._pick_video
                   ).grid(row=0, column=2, **pad)

        ttk.Label(f, text="SRT:").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.var_srt, width=46
                  ).grid(row=1, column=1, **pad)
        ttk.Button(f, text="Browse...", command=self._pick_srt
                   ).grid(row=1, column=2, **pad)

        ttk.Label(f, text="Output:").grid(row=2, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.var_output, width=46
                  ).grid(row=2, column=1, **pad)
        ttk.Button(f, text="Save as...", command=self._pick_output
                   ).grid(row=2, column=2, **pad)

    def _build_style(self, parent: tk.Widget) -> None:
        pad = {"padx": 6, "pady": 4}
        f = ttk.LabelFrame(parent, text="Caption style")
        f.pack(fill="x", pady=(10, 0))

        ttk.Label(f, text="Preset:").grid(row=0, column=0, sticky="w", **pad)
        ttk.Combobox(
            f, textvariable=self.var_preset_label, state="readonly",
            values=[label for _k, label in PRESET_ITEMS], width=44,
        ).grid(row=0, column=1, columnspan=3, sticky="w", **pad)

        ttk.Label(f, text="Font:").grid(row=1, column=0, sticky="w", **pad)
        ttk.Combobox(
            f, textvariable=self.var_font, width=22,
            values=["Arial", "Microsoft YaHei", "SimHei", "SimSun",
                    "Calibri", "Times New Roman", "Verdana", "Tahoma",
                    "Comic Sans MS", "Impact"],
        ).grid(row=1, column=1, sticky="w", **pad)
        ttk.Label(f, text="Size (% height):").grid(row=1, column=2, sticky="e", **pad)
        ttk.Spinbox(f, from_=1.0, to=20.0, increment=0.5,
                    textvariable=self.var_size, width=8
                    ).grid(row=1, column=3, sticky="w", **pad)

        ttk.Label(f, text="Text color:").grid(row=2, column=0, sticky="w", **pad)
        self.btn_color = tk.Button(f, text="(preset)", width=14,
                                   command=self._pick_color)
        self.btn_color.grid(row=2, column=1, sticky="w", **pad)
        ttk.Label(f, text="Outline:").grid(row=2, column=2, sticky="e", **pad)
        self.btn_outline = tk.Button(f, text="(preset)", width=14,
                                     command=self._pick_outline)
        self.btn_outline.grid(row=2, column=3, sticky="w", **pad)

        ttk.Checkbutton(f, text="Bold", variable=self.var_bold
                        ).grid(row=3, column=0, sticky="w", **pad)
        ttk.Button(f, text="Reset colors", command=self._reset_colors
                   ).grid(row=3, column=1, sticky="w", **pad)

        ttk.Label(f, text="H margin %:").grid(row=4, column=0, sticky="w", **pad)
        ttk.Spinbox(f, from_=0, to=40, increment=1,
                    textvariable=self.var_margin_h, width=8
                    ).grid(row=4, column=1, sticky="w", **pad)
        ttk.Label(f, text="V margin %:").grid(row=4, column=2, sticky="e", **pad)
        ttk.Spinbox(f, from_=0, to=40, increment=1,
                    textvariable=self.var_margin_v, width=8
                    ).grid(row=4, column=3, sticky="w", **pad)

        ttk.Label(f, text="Position:").grid(row=5, column=0, sticky="w", **pad)
        ttk.Combobox(
            f, textvariable=self.var_position_label, state="readonly",
            values=[name for name, _v in POSITION_ITEMS], width=22,
        ).grid(row=5, column=1, sticky="w", **pad)

        ttk.Label(
            f, foreground="#666",
            text="Size, margins, outline and shadow are all % of video\n"
                 "dimensions — they auto-scale to any resolution.",
            justify="left",
        ).grid(row=6, column=0, columnspan=4, sticky="w", padx=6, pady=(6, 2))

    def _build_preview(self, parent: tk.Widget) -> None:
        f = ttk.LabelFrame(parent, text="Preview")
        f.pack(fill="both", expand=True)

        self.preview = tk.Canvas(
            f, width=PREVIEW_W, height=PREVIEW_H,
            bg="#0d0d0d", highlightthickness=1, highlightbackground="#555",
        )
        self.preview.pack(padx=10, pady=10)

        self.preview_msg = ttk.Label(
            f, foreground="#666", justify="left",
            text="Load a video to see a real frame here.\nCaption updates live as you tweak style.",
        )
        self.preview_msg.pack(padx=10, pady=(0, 10), anchor="w")

    def _build_run(self, parent: tk.Widget) -> None:
        self.btn_run = ttk.Button(parent, text="Burn subtitles", command=self._run)
        self.btn_run.pack(side="left")
        ttk.Progressbar(parent, variable=self.var_progress, maximum=100, length=600
                        ).pack(side="left", padx=10, fill="x", expand=True)

    # ---------------- ffmpeg state ----------------

    def _refresh_ffmpeg_state(self) -> None:
        if is_ffmpeg_installed():
            self.btn_run.config(text="Burn subtitles", command=self._run)
            if not self.is_running:
                self.var_status.set("Ready.")
            if self.preview_img is None and self.var_video.get():
                vp = Path(self.var_video.get())
                if vp.exists():
                    self._extract_preview_async(vp)
        else:
            self.btn_run.config(text="Download FFmpeg (~100 MB)",
                                command=self._start_ffmpeg_download,
                                state="normal")
            self.var_status.set("FFmpeg not found — click the button to download.")
        self._validate()

    def _start_ffmpeg_download(self) -> None:
        if not messagebox.askyesno(
            "Download FFmpeg",
            "Download ~100 MB from gyan.dev and extract\n"
            "ffmpeg.exe + ffprobe.exe into the project folder?\n\n"
            "(One-time setup. No system install or PATH changes.)",
        ):
            return
        self.btn_run.config(state="disabled")
        self.var_progress.set(0)
        self.var_status.set("Downloading FFmpeg...")

        def cb(stage: str, pct):
            label = {"download": "Downloading FFmpeg",
                     "extract": "Extracting",
                     "done": "Done"}.get(stage, stage)
            if pct is not None:
                self.after(0, lambda p=pct, l=label: (
                    self.var_progress.set(p),
                    self.var_status.set(f"{l}... {p}%"),
                ))
            else:
                self.after(0, lambda l=label: self.var_status.set(f"{l}..."))

        def worker() -> None:
            try:
                download_ffmpeg(progress_cb=cb)
                self.after(0, lambda: messagebox.showinfo(
                    "Done", "FFmpeg installed. You can now burn subtitles."))
            except Exception as exc:
                msg = str(exc)
                self.after(0, lambda: messagebox.showerror(
                    "Download failed",
                    f"{msg}\n\nYou can install manually instead:\n{FFMPEG_HELP}"))
            finally:
                self.after(0, self._refresh_ffmpeg_state)
                self.after(0, lambda: self.var_progress.set(0))

        threading.Thread(target=worker, daemon=True).start()

    # ---------------- file pickers ----------------

    def _pick_video(self) -> None:
        p = filedialog.askopenfilename(
            title="Select video",
            filetypes=[("Video files", "*.mp4 *.avi *.mkv *.mov *.wmv *.flv *.webm *.m4v"),
                       ("All files", "*.*")],
        )
        if not p:
            return
        self.var_video.set(p)
        vp = Path(p)
        if not self.var_output.get():
            self.var_output.set(str(vp.with_name(vp.stem + "_subtitled.mp4")))
        if not self.var_srt.get():
            cand = vp.with_suffix(".srt")
            if cand.exists():
                self.var_srt.set(str(cand))

    def _pick_srt(self) -> None:
        p = filedialog.askopenfilename(
            title="Select SRT",
            filetypes=[("Subtitle files", "*.srt"), ("All files", "*.*")],
        )
        if p:
            self.var_srt.set(p)

    def _pick_output(self) -> None:
        p = filedialog.asksaveasfilename(
            title="Save output as",
            defaultextension=".mp4",
            filetypes=[("MP4", "*.mp4"), ("MKV", "*.mkv"), ("All files", "*.*")],
        )
        if p:
            self.var_output.set(p)

    def _pick_color(self) -> None:
        _, hex_str = colorchooser.askcolor(title="Text color")
        if hex_str:
            self.var_color.set(hex_str)
            self.btn_color.config(text=hex_str, bg=hex_str, fg=self._fg_for(hex_str))

    def _pick_outline(self) -> None:
        _, hex_str = colorchooser.askcolor(title="Outline color")
        if hex_str:
            self.var_outline.set(hex_str)
            self.btn_outline.config(text=hex_str, bg=hex_str, fg=self._fg_for(hex_str))

    def _reset_colors(self) -> None:
        self.var_color.set("")
        self.var_outline.set("")
        for btn in (self.btn_color, self.btn_outline):
            btn.config(text="(preset)", bg="SystemButtonFace", fg="SystemButtonText")

    @staticmethod
    def _fg_for(hex_color: str) -> str:
        h = hex_color.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return "white" if (0.299 * r + 0.587 * g + 0.114 * b) < 128 else "black"

    # ---------------- preset state ----------------

    def _current_preset(self) -> dict:
        return PRESETS.get(self._preset_key(), PRESETS["classic"])

    def _preset_key(self) -> str:
        label = self.var_preset_label.get()
        for k, lbl in PRESET_ITEMS:
            if lbl == label:
                return k
        return PRESET_ITEMS[0][0]

    def _alignment_value(self) -> int:
        label = self.var_position_label.get()
        for name, v in POSITION_ITEMS:
            if name == label:
                return v
        return 2

    def _on_preset_changed(self) -> None:
        # Sync bold checkbox to the new preset's default
        self.var_bold.set(bool(self._current_preset().get("bold", False)))
        self._safe_redraw()

    # ---------------- preview ----------------

    def _on_paths_changed(self) -> None:
        self._validate()
        srt = self.var_srt.get()
        if srt:
            try:
                text = read_first_subtitle(Path(srt))
                self.preview_text = text or SAMPLE_TEXT
            except Exception:
                self.preview_text = SAMPLE_TEXT
        else:
            self.preview_text = SAMPLE_TEXT

        video = self.var_video.get()
        video_path = Path(video) if video else None
        if video_path != self.preview_video_path:
            self.preview_video_path = video_path
            self.preview_img = None
            if (video_path and video_path.exists()
                    and is_ffmpeg_installed()):
                self.preview_msg.config(text="Extracting preview frame...")
                self._extract_preview_async(video_path)
            else:
                self._update_preview_msg()
        self._safe_redraw()

    def _update_preview_msg(self) -> None:
        if not is_ffmpeg_installed():
            msg = "Install FFmpeg to enable video frame preview.\nCaption styling preview still works."
        elif not self.var_video.get():
            msg = "Load a video to see a real frame here.\nCaption updates live as you tweak style."
        elif self.preview_img is None:
            msg = "(frame not available — caption shown on placeholder)"
        else:
            msg = "Caption preview matches the actual burn output proportions."
        self.preview_msg.config(text=msg)

    def _extract_preview_async(self, video_path: Path) -> None:
        target = video_path

        def worker() -> None:
            try:
                extract_preview_frame(
                    target, self.preview_frame_path,
                    max_width=PREVIEW_W - 20, max_height=PREVIEW_H - 20,
                )
                self.after(0, self._load_preview_image)
            except Exception:
                self.after(0, lambda: (
                    self._update_preview_msg(), self._safe_redraw()))

        threading.Thread(target=worker, daemon=True).start()

    def _load_preview_image(self) -> None:
        try:
            if self.preview_frame_path.exists():
                self.preview_img = tk.PhotoImage(file=str(self.preview_frame_path))
            else:
                self.preview_img = None
        except Exception:
            self.preview_img = None
        self._update_preview_msg()
        self._safe_redraw()

    def _safe_redraw(self) -> None:
        try:
            self._preview_redraw()
        except (tk.TclError, ValueError, TypeError):
            pass  # transient bad values from spinboxes mid-typing

    def _preview_redraw(self) -> None:
        c = self.preview
        c.delete("all")

        if self.preview_img is not None:
            fw = self.preview_img.width()
            fh = self.preview_img.height()
        else:
            fw, fh = PREVIEW_W, PREVIEW_H

        fx = (PREVIEW_W - fw) // 2
        fy = (PREVIEW_H - fh) // 2

        # Background
        c.create_rectangle(0, 0, PREVIEW_W, PREVIEW_H, fill="#0d0d0d", width=0)
        if self.preview_img is not None:
            c.create_image(PREVIEW_W // 2, PREVIEW_H // 2, image=self.preview_img)
        else:
            c.create_text(PREVIEW_W // 2, PREVIEW_H // 2 - 12,
                          text="(no video frame)", fill="#555",
                          font=("Arial", 10))

        # Resolve style from preset + overrides
        p = self._current_preset()
        primary_hex = self.var_color.get() or p.get("primary", "#FFFFFF")
        outline_hex = self.var_outline.get() or p.get("outline", "#000000")
        back_hex = p.get("back", "#000000")
        back_alpha = int(p.get("back_alpha", "00"), 16)
        border_style = int(p.get("border_style", 1))
        italic = bool(p.get("italic", False))
        bold = bool(self.var_bold.get())
        fontname = self.var_font.get() or p.get("fontname", "Arial")

        # Sizes — all % of frame height (matches ffmpeg's PlayResY = video_h)
        font_pct = float(self.var_size.get())
        outline_pct = float(p.get("outline_pct", 0))
        shadow_pct = float(p.get("shadow_pct", 0))
        font_size_px = max(8, int(round(fh * font_pct / 100.0)))
        outline_px = max(0, int(round(fh * outline_pct / 100.0)))
        shadow_px = max(0, int(round(fh * shadow_pct / 100.0)))

        weight = "bold" if bold else "normal"
        slant = "italic" if italic else "roman"
        tk_font = (fontname, -font_size_px, weight, slant)

        # Margins + position
        margin_h = max(0, int(round(fw * float(self.var_margin_h.get()) / 100.0)))
        margin_v = max(0, int(round(fh * float(self.var_margin_v.get()) / 100.0)))
        align = self._alignment_value()
        if align in (1, 4, 7):
            tx = fx + margin_h
        elif align in (3, 6, 9):
            tx = fx + fw - margin_h
        else:
            tx = fx + fw // 2
        if align in (7, 8, 9):
            ty = fy + margin_v
        elif align in (4, 5, 6):
            ty = fy + fh // 2
        else:
            ty = fy + fh - margin_v
        anchor = ALIGN_TO_ANCHOR.get(align, "s")
        wrap_px = max(40, fw - 2 * margin_h)

        text = self.preview_text or SAMPLE_TEXT

        if border_style == 3:
            # Opaque (or semi-transparent) box behind text
            text_id = c.create_text(
                tx, ty, text=text, font=tk_font, fill=primary_hex,
                anchor=anchor, width=wrap_px, justify="center",
            )
            bbox = c.bbox(text_id)
            if bbox:
                pad_px = max(2, outline_px // 2 if outline_px else int(font_size_px * 0.15))
                rect_kwargs = {"fill": back_hex, "outline": ""}
                if back_alpha >= 0x40:  # noticeably transparent
                    rect_kwargs["stipple"] = "gray50"
                rect_id = c.create_rectangle(
                    bbox[0] - pad_px, bbox[1] - pad_px,
                    bbox[2] + pad_px, bbox[3] + pad_px,
                    **rect_kwargs,
                )
                c.tag_lower(rect_id, text_id)
        else:
            if shadow_px > 0:
                c.create_text(
                    tx + shadow_px, ty + shadow_px, text=text, font=tk_font,
                    fill="#000", anchor=anchor, width=wrap_px, justify="center",
                )
            if outline_px > 0:
                offsets = []
                for r in range(1, outline_px + 1):
                    offsets += [(-r, 0), (r, 0), (0, -r), (0, r),
                                (-r, -r), (r, r), (-r, r), (r, -r)]
                for dx, dy in offsets:
                    c.create_text(
                        tx + dx, ty + dy, text=text, font=tk_font, fill=outline_hex,
                        anchor=anchor, width=wrap_px, justify="center",
                    )
            c.create_text(
                tx, ty, text=text, font=tk_font, fill=primary_hex,
                anchor=anchor, width=wrap_px, justify="center",
            )

    # ---------------- run ----------------

    def _validate(self) -> None:
        if not is_ffmpeg_installed() or self.is_running:
            return
        ok = bool(self.var_video.get() and self.var_srt.get() and self.var_output.get())
        self.btn_run.config(state="normal" if ok else "disabled")

    def _run(self) -> None:
        cfg = BurnConfig(
            video_path=Path(self.var_video.get()),
            srt_path=Path(self.var_srt.get()),
            output_path=Path(self.var_output.get()),
            preset=self._preset_key(),
            font_name=self.var_font.get() or None,
            font_size_pct=float(self.var_size.get()),
            primary_color=self.var_color.get() or None,
            outline_color=self.var_outline.get() or None,
            bold=bool(self.var_bold.get()),
            margin_h_pct=float(self.var_margin_h.get()),
            margin_v_pct=float(self.var_margin_v.get()),
            alignment=self._alignment_value(),
        )

        if not cfg.video_path.exists():
            messagebox.showerror("Not found", f"Video not found:\n{cfg.video_path}")
            return
        if not cfg.srt_path.exists():
            messagebox.showerror("Not found", f"SRT not found:\n{cfg.srt_path}")
            return

        self.is_running = True
        self.btn_run.config(state="disabled")
        self.var_status.set("Burning...")
        self.var_progress.set(0)

        def cb(pct, line) -> None:
            if pct is not None:
                self.after(0, lambda p=pct: (
                    self.var_progress.set(p),
                    self.var_status.set(f"Burning... {p}%"),
                ))
            elif line:
                self.after(0, lambda l=line: self.var_status.set(l[:120]))

        def worker() -> None:
            try:
                burn(cfg, progress_cb=cb)
                self.after(0, lambda: (
                    self.var_progress.set(100),
                    self.var_status.set(f"Done: {cfg.output_path}"),
                    messagebox.showinfo("Done", f"Saved:\n{cfg.output_path}"),
                ))
            except Exception as exc:
                msg = str(exc)
                self.after(0, lambda: (
                    self.var_status.set("Error."),
                    messagebox.showerror("Error", msg),
                ))
            finally:
                def done():
                    self.is_running = False
                    self._validate()
                self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()


if __name__ == "__main__":
    App().mainloop()
