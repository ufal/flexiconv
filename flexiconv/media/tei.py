"""Harvest media references from the TEI tree a reader kept in the pivot.

Covers TEITOK (``<pb facs>`` relative to Facsimile/, ``<media url>`` relative
to Audio/ or Video/), TEI P5 (``<facsimile><surface><graphic url>``,
``<pb facs="#surface">``) and what the richtext/OCR readers build
(``<figure><graphic url>``, ``<pb facs>`` from hOCR/PAGE/ALTO/PDF bbox).
"""

from __future__ import annotations

from typing import Iterable, Optional

from ..core.model import Document, MediaResource
from . import kinds


def _root(doc: Document):
    return doc.meta.get("_teitok_tei_root")


def _xpath(root, expr: str):
    try:
        return root.xpath(expr)
    except Exception:  # not an lxml element
        return []


def _el_id(el) -> str:
    return el.get("id") or el.get("{http://www.w3.org/XML/1998/namespace}id") or ""


def _by_id(root, ident: str):
    hits = _xpath(root, f".//*[@id='{ident}' or @xml:id='{ident}']") if "'" not in ident else []
    return hits[0] if hits else None


def _surface_image(surface) -> str:
    if surface.get("facs") and not surface.get("facs").startswith("#"):
        return surface.get("facs")
    for g in _xpath(surface, "./*[local-name()='graphic'][@url]"):
        return g.get("url")
    return ""


def _resolve_facs(root, facs: str) -> str:
    """``#id`` pointing at a surface/graphic → its image; anything else as is."""
    facs = (facs or "").strip()
    if not facs.startswith("#"):
        return facs.split()[0] if facs else ""
    target = _by_id(root, facs[1:].split()[0])
    if target is None:
        return ""
    if target.get("url"):
        return target.get("url")
    return _surface_image(target)


def _page(uri: str, ordinal: int, el, n: Optional[str]) -> MediaResource:
    attrs = {"ordinal": ordinal}
    if n:
        attrs["n"] = n
    ident = _el_id(el) or f"page-{ordinal}"
    return MediaResource(id=ident, uri=uri, mime_type=kinds.guess_mime(uri), attrs=attrs, kind=kinds.PAGE)


def tei_pages(doc: Document) -> Iterable[MediaResource]:
    root = _root(doc)
    if root is None:
        return
    ordinal = 0
    seen: set = set()
    for pb in _xpath(root, ".//*[local-name()='pb'][@facs]"):
        uri = _resolve_facs(root, pb.get("facs"))
        if not uri or uri in seen:
            continue
        seen.add(uri)
        ordinal += 1
        yield _page(uri, ordinal, pb, pb.get("n"))
    for surface in _xpath(root, ".//*[local-name()='surface']"):
        uri = _surface_image(surface)
        if not uri or uri in seen:
            continue
        seen.add(uri)
        ordinal += 1
        yield _page(uri, ordinal, surface, surface.get("n"))


def tei_figures(doc: Document) -> Iterable[MediaResource]:
    root = _root(doc)
    if root is None:
        return
    expr = (
        ".//*[local-name()='graphic'][@url]"
        "[not(ancestor::*[local-name()='surface' or local-name()='facsimile'])]"
    )
    for ordinal, g in enumerate(_xpath(root, expr), 1):
        uri = g.get("url")
        mime = g.get("mimeType") or kinds.guess_mime(uri)
        yield MediaResource(
            id=_el_id(g) or f"figure-{ordinal}",
            uri=uri,
            mime_type=mime,
            attrs={"ordinal": ordinal},
            kind=kinds.FIGURE,
        )


def tei_media(doc: Document) -> Iterable[MediaResource]:
    root = _root(doc)
    if root is None:
        return
    for ordinal, m in enumerate(_xpath(root, ".//*[local-name()='media'][@url]"), 1):
        uri = m.get("url")
        mime = m.get("mimeType") or m.get("mimetype") or kinds.guess_mime(uri)
        yield MediaResource(
            id=_el_id(m) or f"media-{ordinal}",
            uri=uri,
            mime_type=mime,
            attrs={"ordinal": ordinal},
            kind=kinds.kind_from_mime(mime),
        )
