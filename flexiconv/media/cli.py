"""``flexiconv extract INPUT [-o DIR]``: write the media a document carries to files."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List, Optional

from . import kinds
from .extract import (
    EXISTS,
    FAILED,
    IN_PLACE,
    SKIPPED,
    WRITTEN,
    ExtractOptions,
    cleanup_reader_temp,
    fetch_context,
    plan_extraction,
    run_extraction,
)

DESCRIPTION = """\
Write the media a document carries or refers to as files: page images
(TEI/TEITOK <pb facs>, <surface>, IIIF URLs; PDF pages rendered with pdftoppm),
figures (<graphic url>; images embedded in EPUB, DOCX, ODT, PDF), audio and
video (<media url>; the media of EAF, TRS, TextGrid, SRT). Works for every
input format flexiconv reads.

Without -o, an input inside a TEITOK project goes to the project's folders
(Facsimile/<id>/, Audio/, Video/, Thumbnails/<id>/); any other input goes to
./<name>_media/. Existing files are kept unless --force is given; the XML is
not changed (--json gives the reference → file mapping).
"""


def make_parser(prog: str = "flexiconv extract") -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=prog, description=DESCRIPTION,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", help="input document (any format flexiconv reads)")
    p.add_argument("-o", "--output", metavar="DIR", help="folder to write the media to")
    p.add_argument("-f", "--from", dest="from_format", metavar="FORMAT", help="input format (default: detected)")
    p.add_argument("--option", help="reader options, as for convert (e.g. pdf=bbox)")
    p.add_argument("--kind", action="append", metavar="KIND",
                   help=f"only these kinds ({', '.join(kinds.ALL_KINDS)}); repeat or comma-separate")
    p.add_argument("--dpi", type=int, default=150, help="resolution of rendered PDF pages (default 150)")
    p.add_argument("--image-format", choices=("png", "jpeg"), default="png",
                   help="file type of rendered PDF pages (default png)")
    p.add_argument("--iiif-size", metavar="SIZE",
                   help="IIIF size for IIIF images, e.g. max, 1200, or pct:50 (default: as referenced)")
    p.add_argument("--no-download", action="store_true", help="skip remote (http/https) media")
    p.add_argument("--search", action="append", default=[], metavar="DIR",
                   help="extra folder to look up relative references in")
    p.add_argument("--nosub", action="store_true",
                   help="TEITOK layout: Facsimile/ and Thumbnails/ without the per-document subfolder")
    p.add_argument("--thumbnails", action="store_true", help="also make thumbnails of the images")
    p.add_argument("--thumb-width", type=int, default=80, help="thumbnail width in pixels (default 80)")
    p.add_argument("--force", action="store_true", help="replace files that already exist")
    p.add_argument("-n", "--dry-run", action="store_true", help="list what would be written, write nothing")
    p.add_argument("--json", action="store_true", help="print the result as JSON")
    p.add_argument("-v", "--verbose", action="store_true", help="tracebacks on errors")
    return p


def _kinds(values: Optional[List[str]]) -> tuple:
    if not values:
        return kinds.ALL_KINDS
    out = []
    for v in values:
        for k in v.split(","):
            k = k.strip().lower().rstrip("s")  # pages -> page
            if k not in kinds.ALL_KINDS:
                raise ValueError(f"unknown kind '{k}' (use {', '.join(kinds.ALL_KINDS)})")
            out.append(k)
    return tuple(out)


def _report(jobs, as_json: bool, input_path: str, dry_run: bool) -> None:
    if as_json:
        print(json.dumps({"input": os.path.abspath(input_path), "dry_run": dry_run,
                          "media": [j.as_dict() for j in jobs]}, ensure_ascii=False, indent=1))
        return
    for j in jobs:
        ref = j.resource.uri if not j.resource.uri.startswith("data:") else "data:..."
        status = "would write" if dry_run and j.status == "planned" else j.status
        line = f"{j.resource.kind}\t{status}\t{ref}\t{j.dest}"
        if j.message:
            line += f"\t({j.message})"
        print(line)
    counts = {}
    for j in jobs:
        counts[j.status] = counts.get(j.status, 0) + 1
    order = (WRITTEN, EXISTS, IN_PLACE, SKIPPED, FAILED, "planned")
    summary = ", ".join(f"{counts[s]} {s}" for s in order if s in counts)
    sys.stderr.write(f"[flexiconv] {len(jobs)} media: {summary}\n")


def main(argv: List[str]) -> int:
    args = make_parser().parse_args(argv)
    try:
        return _run(args)
    except Exception as exc:
        if args.verbose:
            raise
        sys.stderr.write(f"[flexiconv] extract: {exc} (run with -v for details)\n")
        return 2


def _run(args) -> int:
    from ..api import load_document

    if not os.path.isfile(args.input):
        raise FileNotFoundError(f"input not found: {args.input}")
    opts = ExtractOptions(
        out_dir=args.output,
        kinds=_kinds(args.kind),
        dpi=args.dpi,
        image_format=args.image_format,
        iiif_size=args.iiif_size,
        download=not args.no_download,
        force=args.force,
        nosub=args.nosub,
        thumbnails=args.thumbnails,
        thumb_width=args.thumb_width,
        search=args.search,
    )
    doc = load_document(args.input, args.from_format, {"option": args.option} if args.option else {})
    try:
        ctx = fetch_context(args.input, doc, opts)
        jobs = plan_extraction(doc, args.input, opts, ctx)
        if not jobs:
            sys.stderr.write(f"[flexiconv] no media found in {args.input}\n")
            if args.json:
                _report(jobs, True, args.input, args.dry_run)
            return 0
        if not args.dry_run:
            run_extraction(jobs, ctx, opts)
        _report(jobs, args.json, args.input, args.dry_run)
    finally:
        cleanup_reader_temp(doc)
    return 1 if any(j.status == FAILED for j in jobs) else 0
