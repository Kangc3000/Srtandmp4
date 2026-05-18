"""Download platform-specific ffmpeg + ffprobe into a target directory.

Used by build scripts to bundle ffmpeg inside the installer.

Usage:
    python get_ffmpeg.py <platform> <target_dir>
  platform: windows | macos | linux
"""
from __future__ import annotations

import shutil
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

URLS = {
    "windows": "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
    "macos_ffmpeg":  "https://evermeet.cx/ffmpeg/getrelease/zip",
    "macos_ffprobe": "https://evermeet.cx/ffmpeg/getrelease/ffprobe/zip",
    "linux":   "https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz",
}


def _progress(blocknum: int, blocksize: int, totalsize: int) -> None:
    if totalsize > 0:
        pct = min(100, int(100 * blocknum * blocksize / totalsize))
        sys.stdout.write(f"\r  ... {pct}%   ")
        sys.stdout.flush()


def _download(url: str, dest: Path) -> None:
    print(f"  GET {url}")
    urllib.request.urlretrieve(url, str(dest), reporthook=_progress)
    print()


def _extract_zip(zip_path: Path, dest_dir: Path, wanted: dict[str, str]) -> None:
    """`wanted` maps {dest_basename: lowercase substring to match in archive name}."""
    found: dict[str, str | None] = {k: None for k in wanted}
    with zipfile.ZipFile(zip_path) as zf:
        for name in zf.namelist():
            lower = name.lower().replace("\\", "/")
            for basename, needle in wanted.items():
                if found[basename] is None and lower.endswith(needle):
                    found[basename] = name
        missing = [k for k, v in found.items() if v is None]
        if missing:
            raise RuntimeError(f"Archive missing {missing} (URL may have changed)")
        for basename, member in found.items():
            assert member is not None
            with zf.open(member) as src, open(dest_dir / basename, "wb") as dst:
                shutil.copyfileobj(src, dst)
            print(f"  extracted {basename}")


def _extract_tarxz(tar_path: Path, dest_dir: Path, wanted: dict[str, str]) -> None:
    found: dict[str, str | None] = {k: None for k in wanted}
    with tarfile.open(tar_path, "r:xz") as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            lower = member.name.lower().replace("\\", "/")
            for basename, needle in wanted.items():
                if found[basename] is None and lower.endswith(needle):
                    found[basename] = member.name
        missing = [k for k, v in found.items() if v is None]
        if missing:
            raise RuntimeError(f"Archive missing {missing} (URL may have changed)")
        for basename, member_name in found.items():
            assert member_name is not None
            src = tf.extractfile(member_name)
            if src is None:
                raise RuntimeError(f"Could not read {member_name}")
            with src, open(dest_dir / basename, "wb") as dst:
                shutil.copyfileobj(src, dst)
            print(f"  extracted {basename}")


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    plat = sys.argv[1].lower()
    dest = Path(sys.argv[2]).resolve()
    dest.mkdir(parents=True, exist_ok=True)

    print(f"Target: {dest}")
    tmp = Path(tempfile.mkdtemp(prefix="ffmpeg_dl_"))
    try:
        if plat == "windows":
            archive = tmp / "ffmpeg.zip"
            _download(URLS["windows"], archive)
            _extract_zip(archive, dest, {
                "ffmpeg.exe":  "/bin/ffmpeg.exe",
                "ffprobe.exe": "/bin/ffprobe.exe",
            })
        elif plat == "macos":
            for url_key, basename in (("macos_ffmpeg", "ffmpeg"),
                                       ("macos_ffprobe", "ffprobe")):
                arch = tmp / f"{basename}.zip"
                _download(URLS[url_key], arch)
                _extract_zip(arch, dest, {basename: basename})
                (dest / basename).chmod(0o755)
        elif plat == "linux":
            archive = tmp / "ffmpeg.tar.xz"
            _download(URLS["linux"], archive)
            _extract_tarxz(archive, dest, {
                "ffmpeg":  "/ffmpeg",
                "ffprobe": "/ffprobe",
            })
            (dest / "ffmpeg").chmod(0o755)
            (dest / "ffprobe").chmod(0o755)
        else:
            print(f"Unknown platform: {plat!r} (use windows | macos | linux)")
            return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"Done. Bundled FFmpeg in: {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
