# Glosses: the lexical-gloss layer

Interlinear glossed corpora (fieldwork data, DoReCo, Multi-CAST, FLEx and Toolbox projects) gloss every morpheme, and a morpheme gloss mixes meaning and grammar: `be.PST`, `3SG.M-`, `be_there\AOR`, `<AV>go`, `RED~go`. To search a corpus by meaning, or to map which word each language uses for *water* (geomap's translation atlas, `source="gloss"`), only the lexical part is wanted. `flexiconv glosses` writes it onto the tokens:

```xml
<tok lgloss="go|house" lmorph="ba|ruma" lgbase="go|house">baruma<m form="ba-" gloss="go.PST"/><m form="ruma" gloss="house"/></tok>
```

- `lgloss`: the lexical glosses of the word's morphemes, `|`-separated (a compound has several);
- `lmorph`: the morpheme each gloss belongs to, in the same order;
- `lgbase` (with `--base-forms`): the base form of each gloss (`says` → `say`, `children` → `child`).

Declare `lgloss` (and `lgbase`) multivalue with separator `|` in the corpus settings before indexing.

## Usage

```bash
flexiconv glosses xmlfiles/                          # the report only: what would be written
flexiconv glosses xmlfiles/ --write                  # write lgloss and lmorph
flexiconv glosses xmlfiles/ --gloss gls --form txt   # FLEx (flextext) morphemes
flexiconv glosses xmlfiles/ --gloss ge --form mb     # Toolbox tiers (the tier names)
flexiconv glosses xmlfiles/ --word                   # glosses for the whole word on <tok gloss>: split at - and =
flexiconv glosses xmlfiles/ --labels nc,ke,interj    # the corpus's own lower-case category labels
flexiconv glosses xmlfiles/ --base-forms en --base-backend flexitag --base-model english-ewt-ud216 --write
```

Only the `<tok>` start tags change; everything else in the file stays byte for byte. A token that no longer has a lexical gloss loses the attributes, so the step can be run again after changing the labels.

**The report** lists the most frequent lexical glosses, the most frequent glosses without a lexical part, and short lower-case lexical glosses without a vowel. Category labels the rules do not know show up in the first and last lists. Add them with `--labels`.

## How a gloss is read (Leipzig Glossing Rules)

1. A comment in square brackets goes (`be[stem`, `[INT]`). So do the glosses of infixes in angle brackets (`<AV>go`, `all<HPL>`, rule 9). Boundary marks at the edges go (`-GEN.PL`, `=LOC`, `then-`), and `~` inside a gloss is a reduplication boundary (`RED~go`, rule 10).
2. `/`, `;` and `,` separate alternatives, and each gives its own gloss (`what/how` gives *what* and *how*).
3. A gloss is split into parts:
   - at `.`, which marks several meta-language words for one morpheme (`be.PST`, `come.out`);
   - at `\` and `:`, which mark fused categories;
   - at brackets, at `_` and at spaces;
   - where the case changes inside a word (`goPFV`).

   A homonym number at the end goes (`and4`).
4. A part is **grammatical** when:
   - it has no lower-case letter (`1SG`, `NFUT`);
   - it starts with a digit (`3sg`);
   - it is a category label in lower case: the Leipzig abbreviations and common fieldwork labels such as `nvis`, `prx`, `lc` and `interj`. English words among the labels (*all*, *top*, *pass*) count only in capitals;
   - or it is a label written with a capital (`Cl`, `Aux`, `Perf`). A name (*John*) is not one.
5. The other parts, joined by a space, are the lexical gloss (`be_there\AOR` → *be there*).

A hyphen inside one morpheme's gloss is part of the meta-language word (*half-brother*). With `--word`, a word's form and gloss are split at `-` and `=` only when both have the same number of them (rule 2); otherwise the word counts as one morpheme.

These rules are a heuristic: check the report on each new corpus.

## Base forms

Glossers write the meta-language word as it fits the sentence (*says*, *boys*, *noticed*) or in its dictionary form (*say*). With `--base-forms LANG`, each distinct gloss is lemmatized once by a flexipipe model for that language: `flexipipe` must be on PATH, and `FLEXIPIPE_VENV` picks its environment. The glosses go to it as pre-tokenized CoNLL-U, one gloss per sentence. `lgbase` keeps the lemmas next to `lgloss`, so a search can match either (*left* becomes *leave*, which is wrong for the side). The language is declared, never guessed: corpora glossed in Russian or French are run separately with their own language.

## Where it comes from

The rules were first written for a DoReCo test of the gloss atlas. On all 1,209 DoReCo files, this step writes what that script wrote, apart from 8 tokens: `interj` labels, and glosses that are wholly in angle brackets. They were then checked on Multi-CAST, which brought in the infix and reduplication rules and the base forms.
