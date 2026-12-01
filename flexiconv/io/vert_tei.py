"""TEITOK TEI from a strictly read vertical file (vert_strict.py), keeping its structures and every column.

- The first column is the token's text; every other column becomes a `tok` attribute with its value as it is in the
  file (also an empty one). `id` and `join` are TEITOK's own, so such columns become `vrt_id` / `vrt_join`.
- Structures keep their names and attributes. A wrapper (`doc` / `text`) around a document gives its attributes to
  TEI `<text>` (its name, when not `text`, as `vrt_element`); a `text` element further in becomes `<div>` with
  `vrt_element="text"` (TEI `<text>` does not nest).
- `<g/>` (CWB "no space here") becomes `join="right"` on the token before it. Without any `<g/>` in a document and
  with spacing_mode "guess", punctuation decides the spaces (as the loose reader does); otherwise there is a space
  after every token but the last of its element.
- Tokens are `w-1`, `w-2`, … per document; a sentence without an `id` gets `s-1`, `s-2`, ….
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

from lxml import etree

from .teitok_xml import _ensure_tei_header
from .vert_strict import TOKEN_TAG

_RESERVED = {"id", "join"}
_WRAPPERS = {"doc", "text"}


def _attr_names(columns: List[str]) -> List[str]:
    return [f"vrt_{c}" if c in _RESERVED else c for c in columns[1:]]


def _children(el) -> List[etree._Element]:
    return [c for c in el if isinstance(c.tag, str)]


def _convert(src, out_parent, rows: Dict[int, List[str]], names: List[str], state: dict) -> None:
    """src's children, converted, appended to out_parent."""
    for child in _children(src):
        if child.tag == TOKEN_TAG:
            values = rows[int(child.get("n"))]
            state["tok"] += 1
            tok = etree.SubElement(out_parent, "tok", id=f"w-{state['tok']}")
            for name, value in zip(names, values[1:]):
                tok.set(name, value)
            tok.text = values[0]
            state["last"] = tok
        elif child.tag == "g":
            if state.get("last") is not None:
                state["last"].set("join", "right")
            state["glue"] = True
        else:
            tag = "div" if child.tag == "text" else child.tag
            el = etree.SubElement(out_parent, tag, dict(child.attrib))
            if child.tag == "text":
                el.set("vrt_element", "text")
            if tag == "s" and not el.get("id"):
                state["s"] += 1
                el.set("id", f"s-{state['s']}")
            _convert(child, el, rows, names, state)


def _space(body, spacing_mode: str, glued: bool) -> None:
    """Spaces between tokens: from <g/> (join="right"), or guessed from punctuation when the file has no <g/>."""
    guess = spacing_mode == "guess" and not glued
    if guess:
        from .vert import _compute_space_after
    for parent in body.iter():
        if not isinstance(parent.tag, str):
            continue
        kids = _children(parent)
        toks = [k for k in kids if k.tag == "tok"]
        flags = _compute_space_after([t.text or "" for t in toks], "guess") if guess and toks else None
        ti = 0
        for i, k in enumerate(kids):
            last = i == len(kids) - 1
            if k.tag == "tok":
                space = (flags[ti] if flags is not None else k.get("join") != "right") and not last
                ti += 1
                k.tail = " " if space else None
            elif not last:
                k.tail = "\n"


def build_documents(root, rows: Dict[int, List[str]], columns: List[str], *, source_name: str, stem: str,
                    spacing_mode: str = "guess", split: bool = False) -> List[Tuple[str, etree._Element]]:
    """TEI trees (id, TEI root) for the parsed vertical: one, or with `split` one per top-level doc/text."""
    names = _attr_names(columns)
    top = _children(root)
    wrapped = bool(top) and all(c.tag in _WRAPPERS for c in top)
    if split and wrapped and len(top) > 1:
        groups = [[c] for c in top]
    else:
        groups = [top]
    when = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out: List[Tuple[str, etree._Element]] = []
    for n, group in enumerate(groups, 1):
        doc_id = stem if len(groups) == 1 else f"{stem}_{n}"
        tei = etree.Element("TEI")
        _ensure_tei_header(tei, source_filename=source_name, when=when)
        text = etree.SubElement(tei, "text", id=doc_id)
        body = etree.SubElement(text, "body")
        state = {"tok": 0, "s": 0, "last": None, "glue": False}
        if len(group) == 1 and group[0].tag in _WRAPPERS:
            wrapper = group[0]
            for k, v in wrapper.attrib.items():
                text.set(k if k != "id" else "vrt_id", v)
            if wrapper.tag != "text":
                text.set("vrt_element", wrapper.tag)
            _convert(wrapper, body, rows, names, state)
        else:
            holder = etree.Element("holder")
            holder.extend(group)
            _convert(holder, body, rows, names, state)
        _space(body, spacing_mode, state["glue"])
        out.append((doc_id, tei))
    return out


def columns_for(path: str, registry: Optional[str], columns: Optional[List[str]],
                rename: Optional[Dict[str, str]]) -> List[str]:
    """The column names: the registry's, the given ones, or guessed from the first row; renamed as asked."""
    from .vert import _guess_column_names
    from .vert_strict import first_row_width, read_registry_columns

    if registry:
        cols = read_registry_columns(registry)
    elif columns:
        cols = list(columns)
    else:
        cols = _guess_column_names(first_row_width(path) or 1)
    rename = rename or {}
    return [rename.get(c, c) for c in cols]
