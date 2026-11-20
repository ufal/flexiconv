"""List the media of a pivot Document.

A harvester is a function ``(Document) -> Iterable[MediaResource]``. They are
registered in order; the first one to report a reference wins, later reports of
the same reference are dropped (a TEI ``<pb facs>`` and its ``<surface facs>``
name the same image).

Readers put media they know about in ``Document.media`` (audio of EAF/TRS/SRT/
TextGrid, rendered pages of a PDF). Readers that keep a TEI tree
(``meta["_teitok_tei_root"]``) need nothing more: the TEI harvesters read
``<pb facs>``, ``<surface>``, ``<graphic url>`` and ``<media url>`` from it.
"""

from __future__ import annotations

import os
from typing import Callable, Iterable, List, Tuple

from ..core.model import Document, MediaResource
from . import kinds
from .tei import tei_figures, tei_media, tei_pages

Harvester = Callable[[Document], Iterable[MediaResource]]

HARVESTERS: List[Tuple[str, Harvester]] = []


def register_harvester(name: str, fn: Harvester) -> None:
    HARVESTERS.append((name, fn))


def declared_media(doc: Document) -> Iterable[MediaResource]:
    """Media the reader put in Document.media."""
    for res in doc.media.values():
        if not res.kind:
            res.kind = kinds.kind_from_mime(res.mime_type)
            if res.kind == kinds.OTHER:  # MIME type missing or vague ("unknown")
                res.kind = kinds.kind_from_mime(kinds.guess_mime(res.uri))
        yield res


def unreferenced_embedded(doc: Document) -> Iterable[MediaResource]:
    """Files a reader unpacked (``meta["_teitok_image_dir"]``) that no TEI element names,
    such as an EPUB cover image."""
    folder = doc.meta.get("_teitok_image_dir")
    if not folder or not os.path.isdir(folder):
        return
    named = {os.path.basename(kinds.ref_path(r.uri)) for r in tei_pages(doc)}
    named |= {os.path.basename(kinds.ref_path(r.uri)) for r in tei_figures(doc)}
    for ordinal, name in enumerate(sorted(os.listdir(folder)), 1):
        path = os.path.join(folder, name)
        if name in named or name.startswith(".") or not os.path.isfile(path):
            continue
        mime = kinds.guess_mime(name)
        yield MediaResource(id=f"embedded-{ordinal}", uri=path, mime_type=mime,
                            attrs={"ordinal": ordinal}, kind=kinds.kind_from_mime(mime))


register_harvester("declared", declared_media)
register_harvester("tei-pages", tei_pages)
register_harvester("tei-figures", tei_figures)
register_harvester("tei-media", tei_media)
register_harvester("embedded", unreferenced_embedded)


def _key(res: MediaResource) -> tuple:
    return (res.uri, res.attrs.get("source", ""), res.attrs.get("page"))


def collect_media(doc: Document) -> List[MediaResource]:
    """All media of ``doc``, each reference once, in harvester then document order."""
    seen: set = set()
    out: List[MediaResource] = []
    for name, fn in HARVESTERS:
        for res in fn(doc):
            if not res.uri:
                continue
            key = _key(res)
            if key in seen:
                continue
            seen.add(key)
            res.attrs.setdefault("harvester", name)
            out.append(res)
    return out
