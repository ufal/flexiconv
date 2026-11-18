"""TEI P5 output for spoken transcriptions: header statements and <u> utterances.

Used by ``save_tei_p5`` when the document carries a spoken TEITOK tree or licence/provenance
statements; the writer there only knows tokens and sentences, which a spoken tree does not have.
Times stay numeric ``@start``/``@end`` in seconds, as in TEITOK, rather than pointers to a
``<timeline>``.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from lxml import etree

from . import provenance, spoken

TEI_NS = "http://www.tei-c.org/ns/1.0"


def _ns(el: etree._Element) -> None:
    for node in el.iter():
        if isinstance(node.tag, str) and not node.tag.startswith("{"):
            node.tag = f"{{{TEI_NS}}}{node.tag}"


def header(meta: Dict[str, Any], tei_root: Optional[etree._Element] = None) -> Optional[etree._Element]:
    """A namespaced <teiHeader> with title, licence and provenance statements, or None when there are none."""
    if not provenance.has_statements(meta) and tei_root is None:
        return None
    holder = etree.Element("TEI")
    hdr = etree.SubElement(holder, "teiHeader")
    title = meta.get("title") or meta.get("source_filename") or "Transcription"
    etree.SubElement(etree.SubElement(etree.SubElement(hdr, "fileDesc"), "titleStmt"), "title").text = str(title)
    provenance.attach_to_header(holder, meta)
    fdesc = hdr.find("fileDesc")
    if fdesc.find("publicationStmt") is None:
        etree.SubElement(etree.SubElement(fdesc, "publicationStmt"), "p")
    etree.SubElement(etree.SubElement(fdesc, "sourceDesc"), "p").text = "Converted by flexiconv."
    if tei_root is not None:
        url = spoken.media_url(tei_root)
        if url:
            rec = etree.SubElement(etree.SubElement(hdr, "recordingStmt"), "recording", type="audio")
            etree.SubElement(rec, "media", url=url, mimeType="audio/x-wav" if url.lower().endswith(".wav") else "audio/*")
    _ns(hdr)
    return hdr


def _q(name: str) -> str:
    return f"{{{TEI_NS}}}{name}"


def write_utterances(body: etree._Element, tei_root: etree._Element) -> int:
    """Append the utterances of a spoken tree to ``body``; returns how many there were."""
    us = spoken.utterances(tei_root)
    for u in us:
        attrs = {"{http://www.w3.org/XML/1998/namespace}id": u.id}
        if u.who:
            attrs["who"] = u.who
        if u.start is not None:
            attrs["start"] = f"{u.start:g}"
        if u.end is not None:
            attrs["end"] = f"{u.end:g}"
        u_el = etree.SubElement(body, _q("u"), **attrs)
        for it in u.items:
            parent = u_el
            if it.deleted:
                parent = etree.SubElement(u_el, _q("del"), type=it.deleted)
            timing = {k: f"{v:g}" for k, v in (("start", it.start), ("end", it.end)) if v is not None}
            if it.kind in ("word", "text"):
                tag = "pc" if it.kind == "word" and not any(ch.isalnum() for ch in it.text) else "w"
                etree.SubElement(parent, _q(tag), **timing).text = it.text
            elif it.kind == "pause":
                dur = {"dur": f"PT{it.text}S"} if it.text else {}
                etree.SubElement(parent, _q("pause"), **dur, **timing)
            else:
                etree.SubElement(etree.SubElement(parent, _q(it.kind), **timing), _q("desc")).text = it.text
    return len(us)
