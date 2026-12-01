# Vertical / VRT (`vert`)

## Tool and format

- **Tool / ecosystem**: Vertical format is used by [Manatee](https://corpus.manatee.cz/) / [KonText](https://kontext.korpus.cz/), [CWB](https://cwb.sourceforge.io/) (Corpus Workbench), and related corpus tools. Often produced by `teitok2vrt.pl` or CWB decode.
- **Full format name**: Vertical (VRT): one token per line, optional XML tags (`<doc>`, `<text>`, `<s>`), tab- or space-separated columns. No single formal spec; column names often come from a Manatee/CWB registry file.
- **Format specification**: Described in [CWB documentation](https://cwb.sourceforge.io/) and [Manatee/KonText](https://corpus.manatee.cz/) docs; file extensions `.vrt`, `.vert`.

## Origin and purpose

- **Origin**: Vertical format (one token per line, optional XML structure). Used by Manatee, CWB, KonText, and similar corpus back-ends. Often generated from TEITOK via `teitok2vrt.pl` or from CWB decode.
- **Role in Flexiconv**: import VRT/vertical files into TEITOK-style TEI, keeping the file's structures and every column. Column names come from a Manatee/CWB registry or from `--option cols=form,lemma,pos,...`. Optional split: one TEI file per `<doc>`/`<text>` when using `--option split` and an output directory.

Handled by `flexiconv/io/vert.py` (strict reading: `vert_strict.py`, TEI: `vert_tei.py`).

## Minimal example

```
<doc id="doc1">
<s>
The	the	DET
cat	cat	NOUN
sat	sit	VERB
.	.	PUNCT
</s>
</doc>
```

Or without tags, one token per line with blank lines as sentence boundaries; columns can be specified with `--option "cols=form,lemma,pos"`.

## Conversion semantics

- **Reading (`vert` input), strict (the default)**:
  - Columns: the registry's positional attributes in order (`--option registry=PATH`), without the ones declared `DYNAMIC` (Manatee computes those; they are not in the file); or `--option cols=...`; without either, `form, lemma, pos, col4, …` by the width of the first row.
  - Token rows are split on **tabs only** and must have exactly one field per column; a row that does not is an error naming the file and line (a value may contain spaces). A space-separated file gets a pointer to the loose mode.
  - The first column is the token's text; every other column becomes a `<tok>` attribute with its value as it is, an empty one included. `id` and `join` are TEITOK's own, so such columns become `vrt_id` / `vrt_join`. Tokens are `w-1`, `w-2`, … per document.
  - Markup lines are read as XML: every structure keeps its name and attributes (`<p>`, `<s>`, `<ne type="PER">`, …); unbalanced markup is an error. A sentence without an `id` gets `s-1`, `s-2`, ….
  - A document wrapper (`<doc>` / `<text>`) gives its attributes to TEI `<text>` (its own `id` as `vrt_id`, its name as `vrt_element` when not `text`); a `<text>` further in becomes `<div vrt_element="text">` (TEI `<text>` does not nest). Without `split`, several documents of one file stay as they are inside `<body>`.
  - `<g/>` (no space here) becomes `join="right"` on the token before it. Without any `<g/>` and with `--spacing-mode guess` punctuation decides the spaces; otherwise there is a space after every token but the last of its element.
- **Reading, loose (`--option vert_mode=loose`)**: the earlier reader, for space-separated files without a registry: any whitespace separates columns, rows are padded or cut to the column count, a row whose first value is empty is skipped, only `<doc>`/`<text>` (→ `<div>`) and `<s>` (or blank lines) are kept. Use `--vert-no-doc-split` to keep everything in one `<body>`.
- **Both modes**: column names that read as region attributes are refused: a column `cw_feats` in a corpus with a structure `cw` (from the registry's `STRUCTURE` lines or a tag in the file) would be attribute `feats` of `cw` in pando and CWB-style queries. Rename such columns with `--option "rename=cw_feats:cwfeats,cw_span:cwspan"`, or convert anyway with `--option allow_ambiguous_names=1` (fragile: pando-index refuses them too unless forced with `--allow-ambiguous-names`).

- **Writing (`vert` output)**:
  - Not implemented; use TEITOK or teitok-tools for TEI → VRT.
