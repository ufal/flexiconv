"""Token attribute names that read as region attributes downstream.

In pando (and CWB-style query languages) a region attribute is written ``struct_attr``
(``text_genre``, ``s_id``). A token attribute ``cw_feats`` in a corpus with a structure
``cw`` would read as attribute ``feats`` of that structure, and pando refuses to index it.
Readers check their column names here: such names are refused unless renamed (a mapping
``old:new``) or explicitly allowed.
"""

from __future__ import annotations

import warnings
from typing import Dict, Iterable, List, Optional


def parse_rename(value: Optional[str]) -> Dict[str, str]:
    """``"cw_feats:cwfeats,cw_span:cwspan"`` -> ``{"cw_feats": "cwfeats", ...}``."""
    out: Dict[str, str] = {}
    for part in (value or "").split(","):
        part = part.strip()
        if not part:
            continue
        if ":" not in part:
            raise ValueError(f"rename: '{part}' is not old:new")
        old, new = (x.strip() for x in part.split(":", 1))
        if not old or not new:
            raise ValueError(f"rename: '{part}' is not old:new")
        out[old] = new
    return out


def ambiguous_names(names: Iterable[str], structures: Iterable[str]) -> List[str]:
    """The names whose part before the first '_' is one of the structures."""
    structs = {s.lower() for s in structures}
    out = []
    for name in names:
        prefix, sep, rest = name.partition("_")
        if sep and prefix and rest and prefix.lower() in structs:
            out.append(name)
    return out


def check_token_attr_names(names: Iterable[str], structures: Iterable[str], *, allow: bool = False) -> None:
    """Refuse (ValueError) token attribute names that read as region attributes; warn when allowed."""
    bad = ambiguous_names(names, structures)
    if not bad:
        return
    lines = "\n".join(
        f"  {n}  (would read as attribute '{n.partition('_')[2]}' of the structure '{n.partition('_')[0]}')" for n in bad
    )
    msg = (
        "token attribute name(s) that read as region attributes (struct_attr) in queries:\n"
        f"{lines}\n"
        "Rename them (option rename=old:new,...), or convert anyway with option allow_ambiguous_names=1 "
        "(fragile: pando-index refuses them too unless forced)"
    )
    if not allow:
        raise ValueError(msg)
    warnings.warn(msg + " (allowed)")
