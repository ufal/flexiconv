"""Licence and provenance statements of a TEI/TEITOK header, carried through ``Document.meta``.

Tools such as flexasr write the terms under which a transcription may be used into the header
(``publicationStmt/availability/licence``) and the models behind it into ``encodingDesc/appInfo``
and ``editorialDecl``.  Those statements must survive a conversion, also into formats that have no
header.  This module is the single place that

* reads them from a TEI header into ``Document.meta`` (:func:`read_statements`),
* renders them as short human-readable lines (:func:`notice_lines`) for writers of formats
  that only have a comment, a note tier or a cue,
* parses such lines back (:func:`parse_notice_lines`) so readers can restore the statements, and
* writes them into the header of a TEI tree built by a reader (:func:`attach_to_header`).

Meta keys: ``licence`` (list of str), ``availability_status`` (str), ``editorial`` (list of str),
``applications`` (list of dict with ident, version, type, label, desc).
"""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Optional

from lxml import etree

NOTICE_KEYS = ("Licence", "Availability", "Produced with", "Note")
_APP_RE = re.compile(r"^(?P<ident>[^\s\[(]+)(?: \[(?P<version>[^\]]*)\])?(?: \((?P<type>[^,)]*)(?:, (?P<label>[^)]*))?\))?(?:: (?P<desc>.*))?$")


def _local(el: etree._Element) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def _text(el: etree._Element) -> str:
    return " ".join("".join(el.itertext()).split())


def _find_all(root: etree._Element, path: str) -> List[etree._Element]:
    return root.xpath(path)


def read_statements(tei_root: etree._Element, meta: Dict[str, Any]) -> None:
    """Fill the licence/provenance keys of ``meta`` from the TEI header (no-op when absent)."""
    licence = [t for t in (_text(e) for e in _find_all(tei_root, ".//*[local-name()='teiHeader']//*[local-name()='availability']//*[local-name()='licence']")) if t]
    if not licence:
        licence = [t for t in (_text(e) for e in _find_all(tei_root, ".//*[local-name()='teiHeader']//*[local-name()='availability']/*[local-name()='p']")) if t]
    if licence:
        meta["licence"] = licence
    for av in _find_all(tei_root, ".//*[local-name()='teiHeader']//*[local-name()='availability']"):
        if av.get("status"):
            meta["availability_status"] = av.get("status")
            break
    editorial = [t for t in (_text(e) for e in _find_all(tei_root, ".//*[local-name()='teiHeader']//*[local-name()='editorialDecl']/*")) if t]
    if editorial:
        meta["editorial"] = editorial
    apps = []
    for a in _find_all(tei_root, ".//*[local-name()='teiHeader']//*[local-name()='appInfo']/*[local-name()='application']"):
        entry = {"ident": a.get("ident") or "", "version": a.get("version") or "", "type": a.get("type") or ""}
        for child in a:
            if _local(child) in ("label", "desc") and _text(child):
                entry[_local(child)] = _text(child)
        # flexiconv's own conversion stamp is not a statement about the content.
        if entry["ident"] == "flexiconv":
            continue
        apps.append(entry)
    if apps:
        meta["applications"] = apps


def has_statements(meta: Dict[str, Any]) -> bool:
    return any(meta.get(k) for k in ("licence", "availability_status", "editorial", "applications"))


def _app_line(app: Dict[str, str]) -> str:
    head = app.get("ident", "") + (f" [{app['version']}]" if app.get("version") else "")
    kind = ", ".join(x for x in (app.get("type", ""), app.get("label", "")) if x)
    line = f"{head} ({kind})" if kind else head
    if app.get("desc"):
        line += f": {app['desc']}"
    return line


def notice_lines(meta: Dict[str, Any]) -> List[str]:
    """Statements of ``meta`` as ``Key: text`` lines; empty when the document carries none."""
    lines: List[str] = []
    for item in meta.get("licence") or []:
        lines.append(f"Licence: {item}")
    if meta.get("availability_status"):
        lines.append(f"Availability: {meta['availability_status']}")
    for app in meta.get("applications") or []:
        lines.append(f"Produced with: {_app_line(app)}")
    for item in meta.get("editorial") or []:
        lines.append(f"Note: {item}")
    return lines


def parse_notice_lines(lines: Iterable[str]) -> Dict[str, Any]:
    """Inverse of :func:`notice_lines`; returns the recognised meta keys (empty when none)."""
    out: Dict[str, Any] = {}
    for raw in lines:
        key, sep, value = raw.strip().partition(": ")
        if not sep or key not in NOTICE_KEYS:
            continue
        value = value.strip()
        if key == "Licence":
            out.setdefault("licence", []).append(value)
        elif key == "Availability":
            out["availability_status"] = value
        elif key == "Note":
            out.setdefault("editorial", []).append(value)
        else:
            m = _APP_RE.match(value)
            if m:
                out.setdefault("applications", []).append({k: (m.group(k) or "") for k in ("ident", "version", "type", "label", "desc")})
    return out


def is_notice_text(text: str) -> bool:
    """True when ``text`` (a cue, comment or note-tier value) is a notice written by notice_lines."""
    first = (text or "").strip().splitlines()[:1]
    return bool(first) and first[0].partition(": ")[0] in ("Licence", "Availability", "Produced with")


def restore(tei_root: Optional[etree._Element], meta: Dict[str, Any], lines: Iterable[str]) -> bool:
    """Parse notice ``lines`` into ``meta`` and, when given, into the header of ``tei_root``."""
    found = parse_notice_lines(lines)
    if not found:
        return False
    meta.update(found)
    if tei_root is not None:
        attach_to_header(tei_root, meta)
    return True


def _sub(parent: etree._Element, tag: str, before: Iterable[str] = ()) -> etree._Element:
    found = parent.find(tag)
    if found is not None:
        return found
    for name in before:
        anchor = parent.find(name)
        if anchor is not None:
            el = etree.Element(tag)
            anchor.addprevious(el)
            return el
    return etree.SubElement(parent, tag)


def attach_to_header(tei_root: etree._Element, meta: Dict[str, Any]) -> None:
    """Write the statements of ``meta`` into the (namespace-free) TEITOK header of ``tei_root``."""
    if not has_statements(meta):
        return
    header = _sub(tei_root, "teiHeader")
    filedesc = _sub(header, "fileDesc")
    if meta.get("licence") or meta.get("availability_status"):
        pub = _sub(filedesc, "publicationStmt", before=("notesStmt", "sourceDesc"))
        avail = pub.find("availability")
        if avail is None:
            avail = etree.SubElement(pub, "availability")
        if meta.get("availability_status"):
            avail.set("status", meta["availability_status"])
        for item in meta.get("licence") or []:
            etree.SubElement(avail, "licence").text = item
    enc = _sub(header, "encodingDesc")
    if meta.get("editorial"):
        decl = _sub(enc, "editorialDecl")
        for item in meta["editorial"]:
            etree.SubElement(decl, "p").text = item
    if meta.get("applications"):
        info = _sub(enc, "appInfo")
        for app in meta["applications"]:
            el = etree.SubElement(info, "application", ident=app.get("ident", ""))
            for attr in ("version", "type"):
                if app.get(attr):
                    el.set(attr, app[attr])
            if app.get("label"):
                etree.SubElement(el, "label").text = app["label"]
            if app.get("desc"):
                etree.SubElement(el, "desc").text = app["desc"]
