"""Lexical and grammatical parts of a morpheme gloss, by the Leipzig Glossing Rules.

A morpheme gloss mixes meaning and grammar (be.PST, 3SG.M-, be_there\\AOR, <AV>go). Only its lexical part
says what the morpheme means in the meta-language; that part is what a gloss search or a gloss map needs.
One gloss is read as follows:

  1. a comment in square brackets goes ("be[stem", "[INT]"); so do glosses of infixes in angle brackets
     ("<AV>go", "all<HPL>": rule 9 of the Leipzig rules); boundary marks at the edges of the parts go
     (-  =  ~ : "-GEN.PL", "=LOC.SG", "then-"); "~" inside a gloss is a reduplication boundary ("RED~go").
  2. it is split into alternatives at "/", ";" and "," ("what/how", "like;want", "IPFV/be"): each
     alternative gives its own lexical gloss.
  3. an alternative is split into parts at "." (several meta-language elements for one morpheme:
     "be.PST", "come.out", "деревянный.дом"), at "\\" and ":" (fused or non-segmentable categories:
     "be_there\\AOR"), at brackets ("ir(AUX"), at "_" and spaces (one meaning in several words: "be_rich"),
     and where the case changes inside a word ("goPFV", "ProObj"). A homonym number at the end of a part
     goes ("and4", "Dem1").
  4. a part is grammatical when it
       - has no lower-case letter (1SG, NFUT, PL, ****),
       - starts with a digit (3sg, 1pl),
       - is a category label written in lower case (ABBREV: the Leipzig standard abbreviations and labels
         fieldwork corpora write in lower case: nvis, prx, lc …; English words among the Leipzig labels —
         all, top, pass, imp, art, cop — only count when written in capitals),
       - or is a category label written with a capital (TITLE: Cl, Aux, Perf, Subj, Dem …), which sets it
         apart from a name (John).
     Every other part is lexical.
  5. the lexical gloss is the lexical parts in order, joined by a space ("come out", "be rich",
     "назначить место и время"); an alternative without lexical parts gives none.

A corpus with labels of its own adds them (Rules(abbrev=…, title=…)). These are heuristics: run
`flexiconv glosses --report` to see what was read as lexical, and look for labels among it.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import FrozenSet, Iterable, List, Tuple

ABBREV = frozenset('''
abl abs acc adj adv agr antip appl caus clf compl cond cvb dat decl def dem det dist distr du dur
erg excl f foc fut gen incl ind indf inf ins intr ipfv irr loc m n neg nmlz nom obj obl p pfv pl poss
pred prf prs prog proh prox pst ptcp purp q quot recp refl rel res s sbj sbjv sg tr voc
nvis prx lc pron vis sp cp nre medl inc amorph placename propername personname interj
'''.split())
TITLE = ABBREV | frozenset('''
aux perf imprf consec plur sgm sgf ven emph hab mk ext cl subj log pro prop dep sv vbl
'''.split())

_BRACKET = re.compile(r'\[[^\]]*\]?')
_INFIX = re.compile(r'<[^<>]*>')
_ALT = re.compile(r'[/;,]+')
_SPLIT = re.compile(r'[.\\:_()~\s]+')
_CAMEL = re.compile(r'(?<=[a-z])(?=[A-Z])|(?<=[A-Z]{2})(?=[a-z])')
_LETTER = re.compile(r'[^\W\d_]', re.U)
_HOMONYM = re.compile(r'(?<=\D)\d+$')


@dataclass(frozen=True)
class Rules:
    """The category labels: the defaults, plus a corpus's own (lower case for ABBREV, any for TITLE)."""
    abbrev: FrozenSet[str] = ABBREV
    title: FrozenSet[str] = TITLE

    def with_labels(self, labels: Iterable[str]) -> "Rules":
        extra = frozenset(x.strip().lower() for x in labels if x.strip())
        return Rules(self.abbrev | extra, self.title | extra)

    def is_grammatical(self, part: str) -> bool:
        if not part or not _LETTER.search(part):
            return True
        if not any(c.islower() for c in part) or part[0].isdigit():
            return True
        low = part.lower()
        if part == low and low in self.abbrev:
            return True
        if part[0].isupper() and part[1:] == part[1:].lower() and low in self.title:
            return True
        return False

    def lexical(self, gloss: str) -> List[str]:
        """The lexical meanings of one morpheme gloss: a list (one per alternative), empty when it is only grammatical."""
        g = _INFIX.sub(' ', _BRACKET.sub('', gloss or ''))
        out: List[str] = []
        for alt in _ALT.split(g):
            parts = []
            for p in _SPLIT.split(alt):
                for q in _CAMEL.split(p):
                    q = q.strip('-=~()[]{}?!"\'<>')
                    if q[:1].isalpha() and not q.isdigit():
                        q = _HOMONYM.sub('', q)
                    if q and not self.is_grammatical(q):
                        parts.append(q)
            if parts:
                lx = ' '.join(parts)
                if lx not in out:
                    out.append(lx)
        return out


DEFAULT = Rules()


def lexical_glosses(gloss: str, rules: Rules = DEFAULT) -> List[str]:
    return rules.lexical(gloss)


def split_word(form: str, gloss: str) -> List[Tuple[str, str]]:
    """A word glossed as a whole (Leipzig rule 2: "nang-uma" / "PST.AV-field"): its morphemes and their
    glosses, split at "-" and "=" where form and gloss have the same number of them; else the word as one."""
    def parts(s: str) -> List[str]:
        return [x for x in re.split(r'(?<=.)[-=](?=.)', s or '')]
    fs, gs = parts(form), parts(gloss)
    if len(fs) == len(gs) and len(fs) > 1:
        return list(zip(fs, gs))
    return [(form, gloss)]


if __name__ == '__main__':
    import sys
    for a in sys.argv[1:]:
        print(repr(a), '→', lexical_glosses(a))
