# TMX (`tmx`)

## Tool and format

- **Format name**: TMX (Translation Memory eXchange), XML standard for translation memories, originally from LISA/OSCAR.
- **Format specification**: [TMX 1.4b specification](https://www.gala-global.org/sites/default/files/tmx1.4b.pdf) (GALA); root `tmx`, `body`, `tu` (translation unit), `tuv` (variant per language), `seg`. File extension `.tmx`.

## Origin and purpose

- **Origin**: TMX (Translation Memory eXchange), an XML standard for translation memories. Contains `<tu>` (translation units) with `<tuv>` (translation unit variants) per language and segment text.
- **Role in Flexiconv**: import TMX into TEITOK-style TEI with `<div lang="...">` and aligned segments (e.g. `<ab tuid="...">`). Can write one TEI per language with `--option split` and an output directory.

Handled by `flexiconv/io/tmx.py`.

## Minimal example (conceptual)

```xml
<tmx>
  <body>
    <tu>
      <tuv xml:lang="en"><seg>Hello world.</seg></tuv>
      <tuv xml:lang="de"><seg>Hallo Welt.</seg></tuv>
    </tu>
  </body>
</tmx>
```

Flexiconv produces TEI with one part per language, in which the segments of the translation units share a `tuid` (see below).

## Conversion semantics

- **Reading (`tmx` input)**:
  - Each `<tu>` gets an alignment id `STEM:tu-N` (`STEM` is the file name without extension); each `<tuv>` becomes an `<ab tuid="STEM:tu-N">` with the text in that language. The work as a whole is named by `tuid="STEM"` on the language part (the `<div>` in the default mode, the `<text>` in split mode), the same in every language, so tools can tell that the parts are versions of one text.
  - **Default (one file)**: one TEITOK TEI file with one `<div lang="...">` per language under `<text>`:

    ```xml
    <text>
      <div lang="en" tuid="sample">
        <ab tuid="sample:tu-1">Hello</ab>
        <ab tuid="sample:tu-2">Goodbye</ab>
      </div>
      <div lang="fr" tuid="sample">
        <ab tuid="sample:tu-1">Bonjour</ab>
        <ab tuid="sample:tu-2">Au revoir</ab>
      </div>
    </text>
    ```

  - **`--option split` (one file per language)**: one TEI file per language, `STEM-LANG.xml`, written into the output directory (which has to exist): `<text lang="fr" tuid="sample">` with the `<ab>` elements directly inside. Use this for large memories: each version is then its own document, which is what TEITOK, pando and the parallel-texts module of parallel-worlds handle best.
  - Translation units with a `<tuv>` that has no language are skipped for that variant.

- **Using the output**:
  - In the default mode the languages share one file. The parallel-texts module of parallel-worlds reads each `<div lang>` of such a file as a version of the work `tuid`; for anything but small texts separate files (`split`) are faster and simpler.
  - The `tuid` on the `<ab>` elements is what aligns the versions at segment level; run `flexalign` instead when the translation units are not already aligned.

- **Writing (`tmx` output)**:
  - Not implemented; conversion is one-way from TMX to TEITOK TEI.
