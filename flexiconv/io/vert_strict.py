"""Strict reading of vertical (VRT) files: registry-driven columns, tab-separated rows, markup kept as XML.

- Columns come from a CWB/Manatee registry, in order: the top-level `ATTRIBUTE` declarations, without the ones
  declared `DYNAMIC` (computed by Manatee, not stored in the file). Or from an explicit column list.
- A token row is split on tabs only and must have exactly one field per column; anything else is an error
  naming the line (a value may contain spaces).
- Markup lines (a line starting with `<` and containing no tab) are parsed as XML, so structures and their
  attributes are kept, and unbalanced markup is an error too.

The result is a tree: the file's markup, with an element `TOKEN_TAG` (attribute `n` = the line number) where each
token row was; `rows` maps the line numbers to the row's values. The TEI is built from it by `vert_tei.py`.
Approach after the strict reader in the InterCorp review patch set (CNC, 2026-11-28); the DYNAMIC handling, the
error messages and the TEI building are flexiconv's own.
"""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from lxml import etree

TOKEN_TAG = "vrt-row"   # placeholder element for a token row while parsing (never written)
_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.-]*\Z")
_REGISTRY_PART = re.compile(r'"(?:\\.|[^"\\])*"|#[^\n]*|[{}]|[^\s{}"#]+')
_BAD_XML_CHAR = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def read_registry_columns(path: str) -> List[str]:
    """The positional attributes a CWB/Manatee registry declares, in order, without the DYNAMIC ones."""
    with open(path, encoding="utf-8", errors="strict") as f:
        text = f.read()
    parts = [m.group() for m in _REGISTRY_PART.finditer(text) if not m.group().startswith("#")]
    columns: List[str] = []
    depth = 0
    i = 0
    while i < len(parts):
        part = parts[i]
        if part == "{":
            depth += 1
        elif part == "}":
            depth -= 1
            if depth < 0:
                raise ValueError(f"{path}: unexpected '}}' in the registry")
        elif depth == 0 and part == "ATTRIBUTE":
            if i + 1 >= len(parts) or not _NAME.match(parts[i + 1]):
                raise ValueError(f"{path}: ATTRIBUTE without a valid name")
            name = parts[i + 1]
            i += 2
            dynamic = False
            if i < len(parts) and parts[i] == "{":   # the attribute's own block: DYNAMIC means not in the file
                level = 0
                while i < len(parts):
                    if parts[i] == "{":
                        level += 1
                    elif parts[i] == "}":
                        level -= 1
                        if level == 0:
                            i += 1   # past the block's closing brace
                            break
                    elif parts[i] == "DYNAMIC":
                        dynamic = True
                    i += 1
            if not dynamic:
                if name in columns:
                    raise ValueError(f"{path}: positional attribute {name!r} declared twice")
                columns.append(name)
            continue   # i is already past the attribute (and its block)
        i += 1
    if depth:
        raise ValueError(f"{path}: unbalanced braces in the registry")
    if not columns:
        raise ValueError(f"{path}: the registry declares no positional attributes")
    return columns


def read_registry_structures(path: str) -> List[str]:
    """The STRUCTURE names of a CWB/Manatee registry."""
    with open(path, encoding="utf-8", errors="strict") as f:
        return re.findall(r"^\s*STRUCTURE\s+(\S+)", f.read(), flags=re.M)


def first_row_width(path: str) -> int:
    """The number of tab-separated fields of the first token row (0: none), for guessing column names."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line.strip() and not (line.lstrip().startswith("<") and "\t" not in line):
                return len(line.split("\t"))
    return 0


def read_vertical(path: str, columns: List[str]) -> Tuple[etree._Element, Dict[int, List[str]]]:
    """The file's markup as a tree (a `TOKEN_TAG` element per token row) and the rows' values by line number."""
    rows: Dict[int, List[str]] = {}
    markup: List[str] = []
    with open(path, encoding="utf-8", newline=None) as source:
        for number, raw in enumerate(source, 1):
            line = raw[:-1] if raw.endswith("\n") else raw
            if "\t" not in line and line.lstrip().startswith("<"):
                markup.append(line)
                continue
            if not line.strip():
                markup.append("")
                continue
            fields = line.split("\t")
            if len(fields) != len(columns):
                hint = ""
                if len(fields) == 1 and len(line.split()) > 1:
                    hint = " (the columns look space-separated: vert_mode=loose reads such files the old way)"
                raise ValueError(f"{path}:{number}: expected {len(columns)} tab-separated fields "
                                 f"({', '.join(columns)}), found {len(fields)}{hint}")
            if any(_BAD_XML_CHAR.search(v) for v in fields):
                raise ValueError(f"{path}:{number}: a value contains a character XML does not allow")
            rows[number] = fields
            markup.append(f'<{TOKEN_TAG} n="{number}"/>')
    parser = etree.XMLParser(huge_tree=True, remove_blank_text=False, resolve_entities=False, no_network=True)
    try:
        root = etree.fromstring(("<vertical>\n" + "\n".join(markup) + "\n</vertical>").encode("utf-8"), parser)
    except etree.XMLSyntaxError as exc:
        line = max(1, (exc.lineno or 2) - 1)
        raise ValueError(f"{path}:{line}: the markup is not well-formed XML ({exc.msg})") from exc
    # markup lines only: whitespace between elements is layout, not text
    for el in root.iter():
        if isinstance(el.tag, str) and el.text is not None and not el.text.strip():
            el.text = None
        if el.tail is not None and not el.tail.strip():
            el.tail = None
    seen = {int(el.get("n")) for el in root.iter(TOKEN_TAG)}
    if seen != set(rows):
        raise ValueError(f"{path}: a token row ended up inside a tag")
    return root, rows
