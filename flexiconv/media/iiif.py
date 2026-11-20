"""IIIF Image API helpers: recognise image requests, change their size, and
turn an info.json into an image request.

TEITOK ``<pb facs>`` often holds a full IIIF image request
(``.../full/full/0/default.jpg``) or only the image service base; a server
answers the base with its info.json (IIIF Image API 2 §2.2, 3 §2.2).
"""

from __future__ import annotations

import re
from typing import Any, Optional

_REQUEST_RE = re.compile(
    r"^(?P<base>.+?)/(?P<region>full|square|pct:[\d.,]+|\d+,\d+,\d+,\d+)"
    r"/(?P<size>[^/]+)/(?P<rotation>!?\d+(?:\.\d+)?)"
    r"/(?P<quality>default|color|colour|gray|grey|bitonal|native)\.(?P<format>[A-Za-z0-9]+)$"
)


def parse_request(url: str) -> Optional[dict]:
    m = _REQUEST_RE.match(url.split("?", 1)[0])
    return m.groupdict() if m else None


def is_image_request(url: str) -> bool:
    return parse_request(url) is not None


def with_size(url: str, size: Optional[str]) -> str:
    """Replace the size segment of an image request (``891,`` / ``max`` / ``pct:50``)."""
    parts = parse_request(url) if size else None
    if not parts:
        return url
    return "{base}/{region}/{size}/{rotation}/{quality}.{format}".format(**{**parts, "size": size})


def is_image_info(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    context = data.get("@context")
    contexts = context if isinstance(context, list) else [context]
    if any(isinstance(c, str) and "iiif.io/api/image" in c for c in contexts):
        return True
    return str(data.get("protocol", "")).startswith("http://iiif.io/api/image")


def image_url_from_info(data: dict, size: Optional[str] = None) -> Optional[str]:
    ident = data.get("id") or data.get("@id")
    if not ident:
        return None
    context = data.get("@context")
    contexts = context if isinstance(context, list) else [context]
    v2 = any(isinstance(c, str) and "/image/2" in c for c in contexts)
    fmt = "jpg"
    return f"{ident.rstrip('/')}/full/{size or ('full' if v2 else 'max')}/0/default.{fmt}"
