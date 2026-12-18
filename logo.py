"""Finds your logo and makes it video-ready.

Drop your logo image into the `logo/` folder (or `assets/`): png, jpg or webp.
- If it already has a transparent background it is used as is.
- If it has a plain white background, the white is removed automatically.
The ready-to-use copy is saved as assets/logo_ready.png (rebuilt whenever your logo file changes).
"""
from __future__ import annotations
import pathlib
import subprocess

import config

EXTS = (".png", ".webp", ".jpg", ".jpeg")
READY = config.ASSETS / "logo_ready.png"
HEIGHT = 200  # pixels; shown at about half this height in the video, so it stays sharp


def find() -> pathlib.Path | None:
    for folder in (config.ROOT / "logo", config.ASSETS):
        if not folder.is_dir():
            continue
        files = [p for p in folder.iterdir()
                 if p.suffix.lower() in EXTS and p.name != READY.name and not p.name.startswith(".")]
        files.sort(key=lambda p: ("logo" not in p.name.lower(), p.name.lower()))
        if files:
            return files[0]
    return None


def _has_alpha(path: pathlib.Path) -> bool:
    res = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=pix_fmt", "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True)
    fmt = res.stdout.strip()
    return any(k in fmt for k in ("rgba", "bgra", "argb", "abgr", "yuva", "ya8", "pal8"))


def prepare() -> pathlib.Path | None:
    src = find()
    if not src:
        return None
    if READY.exists() and READY.stat().st_mtime >= src.stat().st_mtime:
        return READY
    vf = f"scale=-2:{HEIGHT}:flags=lanczos"
    if not _has_alpha(src):
        vf = "format=rgba,colorkey=white:0.22:0.10," + vf
    else:
        vf = "format=rgba," + vf
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", vf, str(READY)], check=True)
    return READY
