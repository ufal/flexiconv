"""flexiconv glosses: the lexical-gloss layer (lgloss, lmorph, optionally lgbase) on the tokens of TEITOK files.

Without --write nothing is changed: the report shows what would be written. See wiki/Glosses.md.
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import Counter
from typing import List

from ..dates.xmlpatch import PatchError
from .base import BaseFormError, base_forms
from .layer import Options, Result, process
from .leipzig import DEFAULT


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="flexiconv glosses",
        description="Write the lexical part of morpheme glosses onto the tokens (lgloss, with the morphemes in lmorph): "
                    "what a gloss search or a gloss map reads. Grammatical glosses (1SG, PST, be.PST → be) are told apart "
                    "by the Leipzig Glossing Rules. Only <tok> start tags change. Nothing is written without --write.",
    )
    p.add_argument("paths", nargs="*", metavar="PATH", help="TEITOK XML files or directories (*.xml, recursively); default xmlfiles/")
    p.add_argument("--gloss", default="gloss", metavar="ATTR",
                   help="the attribute with the gloss: on <m> (default), or on <tok> with --word. DoReCo: gloss; FLEx: gls; Toolbox: the gloss tier's name (ge)")
    p.add_argument("--form", default="form", metavar="ATTR",
                   help="the attribute with the morpheme's form (DoReCo: form; FLEx: txt; Toolbox: mb); with --word, the token's "
                        "form attribute, else its text")
    p.add_argument("--word", action="store_true",
                   help="the glosses are on <tok>, for the whole word (nang-uma / PST.AV-field): split at - and = where form and gloss match")
    p.add_argument("--labels", default="", metavar="LIST|FILE",
                   help="the corpus's own category labels, read as grammatical (comma-separated, or a file with one per line)")
    p.add_argument("--base-forms", default="", metavar="LANG",
                   help="also write lgbase, the base form of each gloss (says → say), with a flexipipe model for the glosses' language LANG (en)")
    p.add_argument("--base-backend", default="", metavar="BACKEND", help="flexipipe backend for the base forms (default: flexipipe's preference)")
    p.add_argument("--base-model", default="", metavar="MODEL", help="flexipipe model for the base forms")
    p.add_argument("--write", action="store_true", help="write the files (default: only the report)")
    p.add_argument("--top", type=int, default=40, metavar="N", help="glosses listed in the report (default 40)")
    return p


def _files(paths: List[str]) -> List[str]:
    if not paths:
        paths = ["xmlfiles"] if os.path.isdir("xmlfiles") else []
    out = []
    for p in paths:
        if os.path.isdir(p):
            for d, _, fs in os.walk(p):
                out += [os.path.join(d, f) for f in sorted(fs) if f.endswith(".xml")]
        elif os.path.isfile(p):
            out.append(p)
        else:
            print(f"flexiconv glosses: no such file or directory: {p}", file=sys.stderr)
    return sorted(out)


def main(argv: List[str]) -> int:
    a = _parser().parse_args(argv)
    files = _files(a.paths)
    if not files:
        print("flexiconv glosses: no XML files given", file=sys.stderr)
        return 2
    rules = DEFAULT
    if a.labels:
        labels = open(a.labels, encoding="utf-8").read().split() if os.path.isfile(a.labels) else a.labels.split(",")
        rules = rules.with_labels(labels)
    opt = Options(gloss=a.gloss, form=a.form, word=a.word, rules=rules)
    texts = {}
    for f in files:
        with open(f, encoding="utf-8", newline="") as fh:
            texts[f] = fh.read()
    # first pass: the glosses (for the base forms and the report)
    total = Result()
    failed = 0
    for f in files:
        try:
            _, r = process(texts[f], opt)
        except PatchError as e:
            print(f"{f}: not read ({e})", file=sys.stderr)
            failed += 1
            continue
        total.tokens += r.tokens
        total.glosses.update(r.glosses)
        total.grammatical.update(r.grammatical)
    if a.base_forms:
        try:
            bases = base_forms(total.glosses, a.base_forms, a.base_backend, a.base_model)
        except BaseFormError as e:
            print(f"flexiconv glosses: {e}", file=sys.stderr)
            return 1
        opt.base = lambda g: bases.get(g, g)
        changed_base = Counter({f"{g} → {b}": total.glosses[g] for g, b in bases.items() if b != g})
    written = 0
    if a.write:
        for f in files:
            try:
                new, r = process(texts[f], opt)
            except PatchError:
                continue
            if r.changed:
                with open(f, "w", encoding="utf-8", newline="") as fh:
                    fh.write(new)
                written += 1
    print(f"{len(files)} files, {total.tokens} tokens with a lexical gloss, {len(total.glosses)} distinct lexical glosses"
          + (f", {failed} files not read" if failed else ""))
    print("most frequent lexical glosses: " + ", ".join(f"{g} ({n})" for g, n in total.glosses.most_common(a.top)))
    print("most frequent glosses without a lexical part: " + ", ".join(f"{g} ({n})" for g, n in total.grammatical.most_common(min(a.top, 25))))
    # lower-case glosses of up to four letters that look like labels: candidates for --labels
    short = Counter({g: n for g, n in total.glosses.items() if g.isalpha() and g == g.lower() and len(g) <= 4 and not any(c in "aeiouy" for c in g)})
    if short:
        print("lexical glosses without a vowel (labels? add them with --labels): " + ", ".join(f"{g} ({n})" for g, n in short.most_common(20)))
    if a.base_forms:
        print("base forms that differ: " + ", ".join(f"{k} ({n})" for k, n in changed_base.most_common(a.top)))
    if a.write:
        print(f"{written} files written (lgloss, lmorph{', lgbase' if a.base_forms else ''}); declare lgloss"
              + (" and lgbase" if a.base_forms else "") + " multivalue (separator |) in the corpus settings before indexing")
    else:
        print("nothing written: add --write")
    return 0
