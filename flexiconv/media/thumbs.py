"""Thumbnails for extracted images (TEITOK's Thumbnails/ folder).

Backends are tried in order: Pillow, then ImageMagick (``magick`` or
``convert``, as localizefacs.pl used), then macOS ``sips``.
"""

from __future__ import annotations

import shutil
import subprocess
from typing import Callable, List, Optional, Tuple


def _pillow(src: str, dest: str, width: int) -> bool:
    try:
        from PIL import Image  # type: ignore
    except ImportError:
        return False
    with Image.open(src) as im:
        height = max(1, round(im.height * width / im.width))
        im.resize((width, height)).save(dest)
    return True


def _command(*argv_head: str) -> Callable[[str, str, int], bool]:
    def run(src: str, dest: str, width: int) -> bool:
        exe = shutil.which(argv_head[0])
        if not exe:
            return False
        if argv_head[0] == "sips":
            cmd = [exe, "--resampleWidth", str(width), src, "--out", dest]
        else:
            cmd = [exe, *argv_head[1:], src, "-resize", f"{width}x", dest]
        return subprocess.run(cmd, capture_output=True, check=False).returncode == 0

    return run


BACKENDS: List[Tuple[str, Callable[[str, str, int], bool]]] = [
    ("pillow", _pillow),
    ("magick", _command("magick")),
    ("convert", _command("convert")),
    ("sips", _command("sips")),
]


def make_thumbnail(src: str, dest: str, width: int) -> Optional[str]:
    """Write a thumbnail ``width`` pixels wide; returns the backend used, or None."""
    for name, backend in BACKENDS:
        try:
            if backend(src, dest, width):
                return name
        except Exception:
            continue
    return None
