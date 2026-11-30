"""The lexical-gloss layer of a TEITOK file: on every <tok>, the lexical glosses of its morphemes.

    <tok lgloss="go|house" lmorph="ba|ruma">…<m form="ba" gloss="go-PST"/><m form="ruma" gloss="house"/></tok>

lgloss holds the lexical part of each morpheme gloss (leipzig.py), "|"-separated; lmorph the morpheme each
belongs to, in the same order. A search or a gloss map (geomap's transatlas source="gloss") reads them
from an index where lgloss is declared multivalue. With base forms, lgbase holds the dictionary form of each
gloss in the same order (says → say, children → child), so a search for "say" finds both.

Where the glosses are:
  - on <m> elements inside the <tok> (flexiconv's readers: DoReCo gloss/form, FLEx gls/txt, Toolbox
    with the tiers' names: ge/mb …): Options(gloss=…, form=…);
  - or on the <tok> itself, for the whole word (Options(word=True)): the word's form and gloss are split
    into morphemes at "-" and "=" when both have the same number of them (Leipzig rule 2).

The file is changed only in the <tok> start tags (dates/xmlpatch: byte for byte elsewhere). A token
that has no lexical gloss any more loses the three attributes, so the step can be run again.
"""
from __future__ import annotations

import html
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from ..dates import xmlpatch
from .leipzig import DEFAULT, Rules, split_word

ATTRS = ("lgloss", "lmorph", "lgbase")


@dataclass
class Options:
    gloss: str = "gloss"          # the morpheme's (or, with word, the token's) gloss attribute
    form: str = "form"            # the morpheme's form attribute; the token's text when absent
    word: bool = False            # glosses on <tok> for the whole word, not on <m>
    rules: Rules = DEFAULT
    base: Optional[Callable[[str], str]] = None   # gloss → base form (lgbase), or None


@dataclass
class Result:
    tokens: int = 0               # tokens with a lexical gloss
    glosses: Counter = field(default_factory=Counter)   # lexical gloss → occurrences
    grammatical: Counter = field(default_factory=Counter)   # glosses with no lexical part (for the report)
    changed: bool = False


def _value(text: str, a: xmlpatch.Attr) -> str:
    return html.unescape(text[a.value_start:a.value_end])


def _attrs(text: str, tag: xmlpatch.Tag) -> Dict[str, str]:
    return {a.name: _value(text, a) for a in tag.attrs}


def _inner_text(text: str, tag: xmlpatch.Tag, inner: List[xmlpatch.Tag]) -> str:
    """The token's text: what is between its tags, without the markup of elements inside it."""
    if tag.self_closing or tag.close_start is None:
        return ""
    out, i = [], tag.end
    for t in inner:
        out.append(text[i:t.start])
        i = t.end if t.self_closing or t.close_start is None else t.close_start + len(t.name) + 3
    out.append(text[i:tag.close_start])
    return html.unescape("".join(out)).strip()


def _start_tag(tag: xmlpatch.Tag, text: str, values: Dict[str, Optional[str]]) -> str:
    """The start tag with attributes set (value) or removed (None); unchanged attributes stay as written."""
    tag_text = text[tag.start:tag.end]
    edits = []
    have = {a.name: a for a in tag.attrs}
    for name, v in values.items():
        a = have.get(name)
        if a is None:
            continue
        if v is None:   # remove: the attribute and the whitespace before it
            s = text.rfind(name, tag.start, a.value_start)
            while s > tag.start and text[s - 1] in " \t\r\n":
                s -= 1
            edits.append((s - tag.start, a.end - tag.start, ""))
        else:
            edits.append((a.value_start - tag.start, a.value_end - tag.start, xmlpatch.escape_attr(v, a.quote)))
    new = [n for n, v in values.items() if v is not None and n not in have]
    if new:
        pos = (tag.attrs[-1].end if tag.attrs else tag.start + 1 + len(tag.name)) - tag.start
        edits.append((pos, pos, "".join(f' {n}="{xmlpatch.escape_attr(values[n])}"' for n in new)))
    for s, e, r in sorted(edits, reverse=True):
        tag_text = tag_text[:s] + r + tag_text[e:]
    return tag_text


def token_glosses(text: str, tok: xmlpatch.Tag, inner: List[xmlpatch.Tag], opt: Options, res: Result) -> List[Tuple[str, str]]:
    """(lexical gloss, morpheme) pairs of one token, in order."""
    pairs: List[Tuple[str, str]] = []
    morphs = [t for t in inner if t.name == "m"]
    if opt.word:
        a = _attrs(text, tok)
        g = a.get(opt.gloss, "")
        f = a.get(opt.form) or _inner_text(text, tok, inner)
        units = split_word(f, g) if g else []
        if len(units) == 1:
            # form and gloss do not split alike (says-3SG on an unsegmented word): the gloss's morphemes
            # still are, each with the whole word as its form
            parts = split_word(g, g)
            if len(parts) > 1:
                units = [(f, p) for _, p in parts]
    else:
        units = []
        for m in morphs:
            a = _attrs(text, m)
            if a.get(opt.gloss):
                units.append((a.get(opt.form, ""), a[opt.gloss]))
    for form, gloss in units:
        lx = opt.rules.lexical(gloss)
        if not lx:
            res.grammatical[gloss] += 1
        for g in lx:
            pairs.append((g, form.strip("-=~ ") or "_"))
    return pairs


def process(text: str, opt: Options) -> Tuple[str, Result]:
    """The file's text with the layer written, and what was found."""
    res = Result()
    tags = xmlpatch.scan(text)
    edits: List[Tuple[int, int, str]] = []
    i = 0
    while i < len(tags):
        tok = tags[i]
        if tok.name != "tok":
            i += 1
            continue
        j = i + 1
        end = tok.close_start if tok.close_start is not None else tok.end
        while j < len(tags) and tags[j].start < end:
            j += 1
        inner = tags[i + 1:j]
        pairs = token_glosses(text, tok, inner, opt, res)
        have = {a.name for a in tok.attrs}
        if pairs:
            res.tokens += 1
            for g, _ in pairs:
                res.glosses[g] += 1
            values: Dict[str, Optional[str]] = {"lgloss": "|".join(g for g, _ in pairs), "lmorph": "|".join(m for _, m in pairs)}
            values["lgbase"] = "|".join(opt.base(g) for g, _ in pairs) if opt.base else None
        else:
            values = {n: None for n in ATTRS}
        values = {n: v for n, v in values.items() if v is not None or n in have}
        if values:
            old = text[tok.start:tok.end]
            new = _start_tag(tok, text, values)
            if new != old:
                edits.append((tok.start, tok.end, new))
        i += 1   # tokens inside tokens (dtok) are looked at too
    if not edits:
        return text, res
    out, last = [], 0
    for s, e, r in edits:
        out.append(text[last:s])
        out.append(r)
        last = e
    out.append(text[last:])
    res.changed = True
    return "".join(out), res
