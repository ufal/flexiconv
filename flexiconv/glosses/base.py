"""Base forms of lexical glosses (says → say, children → child, was born → be bear), for lgbase.

Fieldwork glossers write the meta-language word as it fits the sentence (says, has, boys) or as a
dictionary form (say). A search should find both, so each distinct gloss gets the lemmas of its words,
made by a flexipipe model for the meta-language (flexipipe on PATH; FLEXIPIPE_VENV picks its
environment). The glosses go in as pre-tokenized CoNLL-U, one gloss per sentence, so nothing is
re-split. Which language the glosses are in is declared by the caller (--base-forms LANG), never guessed.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from typing import Dict, Iterable, List


class BaseFormError(Exception):
    pass


def _base(word: str, lemma: str) -> str:
    """One word's base form: the lemma in lower case, but a name stays as written (Qo, Wōwut: the lemma
    is the word itself) and so does a word in another script or with letters the meta-language does not
    use (fāngzhàng: an English model would cut it)."""
    if not word.isascii() or (word[:1].isupper() and lemma.lower() == word.lower()):
        return word
    return lemma.lower()


def base_forms(glosses: Iterable[str], language: str, backend: str = "", model: str = "") -> Dict[str, str]:
    """gloss → its words' lemmas joined by a space (the gloss itself where the model gives nothing)."""
    items: List[str] = sorted({g for g in glosses if g.strip()})
    if not items:
        return {}
    with tempfile.TemporaryDirectory() as d:
        src, dst = os.path.join(d, "glosses.conllu"), os.path.join(d, "lemmas.conllu")
        with open(src, "w", encoding="utf-8") as f:
            for n, g in enumerate(items, 1):
                f.write(f"# sent_id = g{n}\n")
                for i, w in enumerate(g.split(), 1):
                    f.write(f"{i}\t{w}\t_\t_\t_\t_\t_\t_\t_\t_\n")
                f.write("\n")
        cmd = ["flexipipe", "process", "--input", src, "--output", dst, "--input-format", "conllu",
               "--output-format", "conllu", "--mode", "pretokenized", "--language", language]
        if backend:
            cmd += ["--backend", backend]
        if model:
            cmd += ["--model", model]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True)
        except FileNotFoundError:
            raise BaseFormError("base forms need flexipipe on PATH")
        if r.returncode or not os.path.exists(dst):
            raise BaseFormError("flexipipe failed: " + (r.stderr or r.stdout)[-800:])
        lemmas: List[List[str]] = []
        cur: List[str] = []
        with open(dst, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line:
                    if cur:
                        lemmas.append(cur)
                        cur = []
                    continue
                if line.startswith("#"):
                    continue
                c = line.split("\t")
                if len(c) < 3 or "-" in c[0] or "." in c[0]:
                    continue
                cur.append(c[2] if c[2] not in ("", "_") else c[1])
            if cur:
                lemmas.append(cur)
    if len(lemmas) != len(items):
        raise BaseFormError(f"flexipipe gave {len(lemmas)} sentences for {len(items)} glosses")
    out = {}
    for g, ls in zip(items, lemmas):
        if len(ls) != len(g.split()):
            out[g] = g
        else:
            out[g] = " ".join(_base(w, l) for w, l in zip(g.split(), ls))
    return out
