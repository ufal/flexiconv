# Media extraction

`flexiconv extract` writes the media a document carries or refers to as files: page images, figures, audio and
video. It works for every input format flexiconv reads, because it works from the pivot document, not from the
input format: each reader keeps the media it finds, and `extract` writes them out.

```bash
flexiconv extract INPUT [-o DIR] [OPTIONS]
```

| input | what comes out |
| --- | --- |
| TEITOK / TEI XML | page images of `<pb facs>` and `<facsimile><surface>` (local files, http(s) and IIIF URLs, `facs="#surface-id"`); figures of `<graphic url>`; audio and video of `<media url>` |
| PDF | every page rendered as an image with pdftoppm (`--dpi`, `--image-format`); the images embedded in the PDF as figures |
| EPUB, DOCX | the embedded images, including those the text does not show (such as an EPUB cover) |
| PAGE XML, ALTO, hOCR | the page image each page names |
| EAF, CHAT, Transcriber, TextGrid, SRT, EXMARaLDA | the audio or video the transcript names |

## Where the files go

- With `-o DIR`: everything goes into `DIR`; thumbnails into `DIR/thumbnails/`.
- Without `-o`, for a file inside a TEITOK project (a folder with `Resources/settings.xml`): the project folders
  TEITOK reads them from: images in `Facsimile/<id>/` (`--nosub`: `Facsimile/`), thumbnails in
  `Thumbnails/<id>/`, audio in `Audio/`, video in `Video/`. A file that is already in one of these folders is
  reported as `in place` and not copied.
- Without `-o`, for any other file: `./<name>_media/`.

File names:

- a local file keeps its name;
- a page that is not a local file becomes `<name>_<n>.<ext>`, with `n` the page number (`pb/@n` or the PDF
  page) or else its position. This is how TEITOK's `localizefacs.pl` names downloaded facsimiles, so
  `Facsimile/ms1/ms1_12r.jpg` is the image of `<pb n="12r">` in `xmlfiles/ms1.xml`;
- a figure that is not a local file becomes `<name>_fig<k>.<ext>`;
- when two files would get the same name, the second gets `-2`, and so on.

**Existing files are kept.** A file that already exists is reported as `exists` and left alone, since it may
have been corrected by hand; `--force` replaces it. The input document is never changed: the references in the
XML stay as they are. `--json` gives the mapping from each reference to its file, to rewrite references with
a tool that keeps the rest of the file byte for byte.

## Options

| option | meaning |
| --- | --- |
| `-o DIR` | folder to write to |
| `-f FORMAT`, `--option ...` | input format and reader options, as for `convert` (e.g. `--option pdf=bbox`) |
| `--kind KIND` | only `page`, `figure`, `audio`, `video` or `other`; repeat or comma-separate |
| `--dpi N` | resolution of rendered PDF pages (default 150) |
| `--image-format png\|jpeg` | file type of rendered PDF pages (default png) |
| `--iiif-size SIZE` | the IIIF size to request, e.g. `max`, `1200,` (1200 pixels wide) or `pct:50` |
| `--no-download` | skip http(s) media |
| `--search DIR` | another folder to look up relative references in |
| `--thumbnails`, `--thumb-width N` | also make thumbnails (default 80 pixels wide; uses Pillow, ImageMagick or macOS `sips`) |
| `--nosub` | TEITOK layout without the per-document subfolder |
| `--force` | replace existing files |
| `-n`, `--dry-run` | list what would be written |
| `--json` | print the result as JSON |

The exit code is 0 when everything was written or already there, 1 when some media could not be obtained (a
reference that is not found, a download that fails), and 2 when the input could not be read.

## Examples

```bash
# Render the pages of a scanned edition at 150 dpi into a TEITOK project's Facsimile folder
flexiconv extract edition.pdf --kind page -o myproject/Facsimile/edition

# Download the IIIF images of a TEITOK file, 1200 pixels wide, with thumbnails
cd myproject && flexiconv extract xmlfiles/ms1.xml --iiif-size 1200, --thumbnails

# What would an EPUB give?
flexiconv extract book.epub -n
```

## Looking up relative references

A relative reference is looked up, in this order: in the folder where the reader unpacked embedded files (EPUB,
DOCX, PDF), in the folders given with `--search`, in the TEITOK project's `Facsimile/` (images) or `Audio/` and
`Video/` (audio and video), and next to the input file. A Transcriber file names its audio without an
extension; the usual audio extensions are tried.

## IIIF

A `facs` that is a IIIF image request (`.../full/full/0/default.jpg`) is downloaded as it is, or with the size
of `--iiif-size`. A `facs` that names only the image service (`https://server/iiif/2/abc`) is followed to its
`info.json`, and the full image is requested from it. IIIF presentation manifests are not read.

## For developers

The code is in `flexiconv/media/`. Media are `MediaResource` objects of the pivot (`flexiconv.core.model`),
with a `kind` (`page`, `figure`, `audio`, `video`, `other`).

- **Harvesters** (`collect.py`) list the media of a document: what the reader put in `Document.media`, then
  what the TEI tree it kept names (`tei.py`), then embedded files nothing names. A reader for a new format
  needs nothing extra when it builds a TEI tree with `<pb facs>`, `<graphic url>` or `<media url>`; otherwise
  it adds `MediaResource` entries to `Document.media` (the PDF reader adds one per page, with
  `attrs={"source": "pdf-page", "page": n}`).
- **Fetchers** (`sources.py`) obtain one resource: `file`, `http`/`https` (with IIIF), `data` (data: URIs) and
  `pdf-page`. A resource names its fetcher in `attrs["source"]`, or else the URI scheme decides.
  `register_fetcher` adds one.
- `naming.py`, `layout.py` and `thumbs.py` decide names, folders and thumbnails; `extract.py` plans and runs;
  `cli.py` is the command.
