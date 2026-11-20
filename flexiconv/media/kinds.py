"""Media kinds and how to guess them from a MIME type or a file name."""

from __future__ import annotations

import mimetypes
import os
from urllib.parse import urlparse

PAGE = "page"
FIGURE = "figure"
AUDIO = "audio"
VIDEO = "video"
OTHER = "other"

ALL_KINDS = (PAGE, FIGURE, AUDIO, VIDEO, OTHER)
IMAGE_KINDS = (PAGE, FIGURE)

_EXTRA_TYPES = {
    ".jp2": "image/jp2",
    ".webp": "image/webp",
    ".opus": "audio/ogg",
    ".flac": "audio/flac",
    ".m4a": "audio/mp4",
    ".mkv": "video/x-matroska",
}


def ref_path(uri: str) -> str:
    """The path part of a reference (URL path, or the string itself)."""
    if "://" in uri:
        return urlparse(uri).path
    return uri.split("#", 1)[0].split("?", 1)[0]


def guess_mime(uri: str) -> str:
    if uri.startswith("data:"):
        return uri[5:].split(";", 1)[0].split(",", 1)[0]
    ext = os.path.splitext(ref_path(uri))[1].lower()
    if ext in _EXTRA_TYPES:
        return _EXTRA_TYPES[ext]
    return mimetypes.guess_type("x" + ext)[0] or "" if ext else ""


def kind_from_mime(mime: str, default: str = OTHER) -> str:
    major = (mime or "").split("/", 1)[0].lower()
    return {"audio": AUDIO, "video": VIDEO, "image": FIGURE}.get(major, default)


def ext_for_mime(mime: str) -> str:
    mime = (mime or "").split(";", 1)[0].strip().lower()
    for ext, m in _EXTRA_TYPES.items():
        if m == mime:
            return ext
    if mime == "image/jpeg":
        return ".jpg"
    return mimetypes.guess_extension(mime) or "" if mime else ""
