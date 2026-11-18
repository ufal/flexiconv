"""Utterances of a TEITOK spoken-transcription tree, as plain Python objects.

Every spoken writer (SRT, EXB, EAF, TextGrid, ...) needs the same thing from the TEI tree kept in
``Document.meta['_teitok_tei_root']``: the ``<u>`` elements wherever they sit (directly under
``<text>``, under ``<body>``, or in ``<ab>/<ug>`` as the TRS and EAF readers write them), with their
speaker, times and the words, pauses, fillers and incidents inside.  This module extracts that once.

``<del>`` (a disfluency such as a repetition) keeps its words, marked ``deleted``; ``<pause>``,
``<vocal>`` and ``<incident>`` become items of their own kind.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional

from lxml import etree

_PUNCT = re.compile(r"^[^\w]+$")


@dataclass
class Item:
    kind: str  # "word", "pause", "vocal", "incident" or "text" (untokenised content)
    text: str = ""
    start: Optional[float] = None
    end: Optional[float] = None
    deleted: str = ""  # reason of the enclosing <del> ("del" when it has none), empty otherwise


@dataclass
class Utterance:
    id: str
    who: str
    start: Optional[float]
    end: Optional[float]
    items: List[Item] = field(default_factory=list)

    def text(self, verbatim: bool = False, deleted_marks: Optional[Dict[str, str]] = None) -> str:
        """Running text. Verbatim keeps pauses ``(0.54)``, fillers/incidents ``((uh))`` and deleted words.

        ``deleted_marks`` maps a <del> reason to a format with ``{}`` for the word (e.g. ``"{} [/]"``).
        """
        out = ""
        for it in self.items:
            if it.kind in ("word", "text"):
                if it.deleted and not verbatim:
                    continue
                piece = (deleted_marks or {}).get(it.deleted, "{}").replace("{}", it.text) if it.deleted else it.text
            elif not verbatim:
                continue
            elif it.kind == "pause":
                piece = f"({it.text})" if it.text else "(.)"
            else:
                piece = f"(({it.text}))"
            if not piece:
                continue
            glue = it.kind == "word" and _PUNCT.match(it.text) is not None
            out += piece if (glue or not out) else " " + piece
        return out.strip()


def _num(value: Optional[str]) -> Optional[float]:
    try:
        return float(value) if value not in (None, "") else None
    except ValueError:
        return None


def _name(el: etree._Element) -> str:
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def _xml_id(el: etree._Element) -> str:
    return el.get("id") or el.get("{http://www.w3.org/XML/1998/namespace}id") or ""


def _items(u: etree._Element) -> List[Item]:
    items: List[Item] = []

    def walk(el: etree._Element, deleted: str) -> None:
        for child in el:
            name = _name(child)
            if name == "tok":
                text = "".join(child.itertext()).strip()
                if text:
                    items.append(Item("word", text, _num(child.get("start")), _num(child.get("end")), deleted))
            elif name == "pause":
                dur = child.get("dur") or ""
                dur = f"{float(dur):g}" if _num(dur) is not None else dur
                items.append(Item("pause", dur, _num(child.get("start")), _num(child.get("end"))))
            elif name in ("vocal", "incident"):
                desc = next((c for c in child if _name(c) == "desc"), None)
                text = " ".join("".join((desc if desc is not None else child).itertext()).split())
                items.append(Item(name, text, _num(child.get("start")), _num(child.get("end"))))
            elif name == "del":
                walk(child, child.get("reason") or "del")
            elif name in ("desc", "dtok"):
                continue
            else:
                walk(child, deleted)

    walk(u, "")
    if not items:
        text = " ".join("".join(u.itertext()).split())
        if text:
            items.append(Item("text", text))
    return items


def utterances(tei_root: etree._Element) -> List[Utterance]:
    """All ``<u>`` of the text in document order (an ``<u>`` inside an ``<u>`` is part of the outer one)."""
    out: List[Utterance] = []
    for text_el in (e for e in tei_root.iter() if _name(e) == "text"):
        for u in (e for e in text_el.iter() if _name(e) == "u"):
            if any(_name(a) == "u" for a in u.iterancestors()):
                continue
            items = _items(u)
            start, end = _num(u.get("start")), _num(u.get("end"))
            timed = [i for i in items if i.start is not None]
            if start is None and timed:
                start = timed[0].start
            if end is None and timed:
                end = max(i.end if i.end is not None else i.start for i in timed)
            out.append(Utterance(_xml_id(u) or f"u-{len(out) + 1}", u.get("who") or "", start, end, items))
        break
    return out


def timed_utterances(tei_root: etree._Element) -> List[Utterance]:
    """Utterances with both times, in order of start; raises when there are none."""
    us = utterances(tei_root)
    if not us:
        raise ValueError("TEI document has no <u> utterances; there is nothing time-aligned to write")
    timed = [u for u in us if u.start is not None and u.end is not None]
    if not timed:
        raise ValueError("TEI utterances have no @start/@end times")
    return sorted(timed, key=lambda u: u.start)


def speakers(us: List[Utterance]) -> List[str]:
    """Distinct speaker codes in order of first appearance ('SPK' for utterances without @who)."""
    seen: Dict[str, None] = {}
    for u in us:
        seen.setdefault(u.who or "SPK", None)
    return list(seen)


def tei_of(doc) -> etree._Element:
    root = doc.meta.get("_teitok_tei_root")
    if not isinstance(root, etree._Element):
        raise ValueError("Document has no TEI tree in doc.meta['_teitok_tei_root']; it is not a spoken transcription")
    return root


def media_url(tei_root: etree._Element) -> str:
    media = tei_root.xpath(".//*[local-name()='teiHeader']//*[local-name()='media']")
    return (media[0].get("url") or "") if media else ""


def utterance_iter(doc) -> Iterator[Utterance]:
    return iter(timed_utterances(tei_of(doc)))
