"""File names for extracted media.

- a local file keeps its own name;
- a page that is not a local file is ``<stem>_<n>.<ext>``, with ``n`` the page
  number (``pb/@n``, PDF page) or else its position — as TEITOK's
  localizefacs.pl names downloaded facsimiles;
- a figure that is not a local file is ``<stem>_fig<k>.<ext>``;
- remote audio/video keeps the URL's file name when it has one.
"""

from __future__ import annotations

import os
import re
from typing import Iterable, Optional

from ..core.model import MediaResource
from . import kinds

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def safe(label: object) -> str:
    return _UNSAFE.sub("_", str(label or "")).strip("._")


def file_name(res: MediaResource, ext: str, stem: str, *, local: Optional[str]) -> str:
    """``local``: the local file the resource already is, if any."""
    own = os.path.basename(kinds.ref_path(res.uri).rstrip("/"))
    if local:
        return own if own and os.path.splitext(own)[1] else os.path.basename(local)
    ordinal = res.attrs.get("ordinal") or 1
    if res.kind == kinds.PAGE:
        label = safe(res.attrs.get("page") or res.attrs.get("n")) or str(ordinal)
        return f"{stem}_{label}{ext}"
    if res.kind in (kinds.AUDIO, kinds.VIDEO) and own and os.path.splitext(own)[1]:
        return safe(own)
    prefix = "fig" if res.kind == kinds.FIGURE else res.kind
    return f"{stem}_{prefix}{ordinal}{ext}"


def unique(name: str, taken: Iterable[str]) -> str:
    taken = set(taken)
    if name not in taken:
        return name
    root, ext = os.path.splitext(name)
    i = 2
    while f"{root}-{i}{ext}" in taken:
        i += 1
    return f"{root}-{i}{ext}"
