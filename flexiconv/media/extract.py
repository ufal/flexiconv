"""Plan and run a media extraction from a pivot Document.

``plan_extraction`` decides, for each resource ``collect_media`` finds, which
fetcher obtains it and which file it becomes; ``run_extraction`` does it.
Existing files are never replaced without ``force``; a local reference that
already is the target file is reported as ``in place``.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from ..core.model import Document, MediaResource
from . import kinds, naming
from .collect import collect_media
from .layout import FlatLayout, TeitokLayout, find_teitok_project, search_dirs
from .sources import FetchContext, Fetcher, source_of
from .thumbs import make_thumbnail

# Job states
PLANNED = "planned"
WRITTEN = "written"
EXISTS = "exists"
IN_PLACE = "in place"
SKIPPED = "skipped"
FAILED = "failed"


@dataclass
class ExtractOptions:
    out_dir: Optional[str] = None  # None: TEITOK project folders, else ./<stem>_media
    kinds: Sequence[str] = kinds.ALL_KINDS
    dpi: int = 150
    image_format: str = "png"
    iiif_size: Optional[str] = None
    download: bool = True
    force: bool = False
    nosub: bool = False
    thumbnails: bool = False
    thumb_width: int = 80
    search: Sequence[str] = ()
    timeout: float = 60.0


@dataclass
class Job:
    resource: MediaResource
    fetcher: Fetcher
    dest: str
    status: str = PLANNED
    message: str = ""
    thumbnail: Optional[str] = None
    source_path: Optional[str] = None  # local file it comes from, when there is one

    def as_dict(self) -> dict:
        res = self.resource
        out = {
            "id": res.id,
            "kind": res.kind,
            "ref": res.uri if not res.uri.startswith("data:") else res.uri[:40] + "...",
            "source": self.fetcher.name,
            "file": self.dest,
            "status": self.status,
        }
        for key in ("n", "page"):
            if key in res.attrs:
                out[key] = res.attrs[key]
        if self.message:
            out["message"] = self.message
        if self.thumbnail:
            out["thumbnail"] = self.thumbnail
        return out


def _layout(input_path: str, doc: Document, opts: ExtractOptions, project: Optional[str]):
    stem = os.path.splitext(os.path.basename(input_path))[0] or doc.id or "document"
    if opts.out_dir:
        return FlatLayout(os.path.abspath(opts.out_dir))
    if project:
        return TeitokLayout(project, stem, nosub=opts.nosub)
    return FlatLayout(os.path.abspath(f"{stem}_media"))


def fetch_context(input_path: str, doc: Document, opts: ExtractOptions) -> FetchContext:
    project = find_teitok_project(input_path)
    return FetchContext(
        search_dirs=search_dirs(
            input_path,
            image_dir=doc.meta.get("_teitok_image_dir"),
            project=project,
            extra=[os.path.abspath(d) for d in opts.search],
        ),
        dpi=opts.dpi,
        image_format=opts.image_format,
        iiif_size=opts.iiif_size,
        download=opts.download,
        timeout=opts.timeout,
    )


def plan_extraction(doc: Document, input_path: str, opts: ExtractOptions,
                    ctx: Optional[FetchContext] = None) -> List[Job]:
    ctx = ctx or fetch_context(input_path, doc, opts)
    layout = _layout(input_path, doc, opts, find_teitok_project(input_path))
    stem = os.path.splitext(os.path.basename(input_path))[0] or "document"
    wanted = set(opts.kinds)
    taken: dict = {}
    jobs: List[Job] = []
    for res in collect_media(doc):
        if res.kind not in wanted:
            continue
        fetcher = source_of(res)
        local = fetcher.locate(res, ctx)
        if local and layout.keeps(local):
            jobs.append(Job(res, fetcher, local, status=IN_PLACE, source_path=local))
            continue
        ext = fetcher.suggest_ext(res, ctx) or (os.path.splitext(local)[1] if local else "")
        name = naming.file_name(res, ext, stem, local=local)
        folder = layout.dir_for(res.kind)
        name = naming.unique(name, taken.setdefault(folder, set()))
        taken[folder].add(name)
        job = Job(res, fetcher, os.path.join(folder, name), source_path=local)
        if fetcher.remote and not opts.download:
            job.status, job.message = SKIPPED, "remote (--no-download)"
        elif fetcher.name == "file" and not local:
            job.status, job.message = FAILED, "not found locally"
        jobs.append(job)
    if opts.thumbnails:
        thumb_dir = layout.thumb_dir()
        for job in jobs:
            if job.resource.kind in kinds.IMAGE_KINDS:
                job.thumbnail = os.path.join(thumb_dir, os.path.basename(job.dest))
    return jobs


def _same_file(a: Optional[str], b: str) -> bool:
    try:
        return bool(a) and os.path.exists(b) and os.path.samefile(a, b)
    except OSError:
        return False


def _run_one(job: Job, ctx: FetchContext, force: bool) -> None:
    if _same_file(job.source_path, job.dest):
        job.status = IN_PLACE
    elif os.path.exists(job.dest) and not force:
        job.status = EXISTS
    else:
        os.makedirs(os.path.dirname(job.dest) or ".", exist_ok=True)
        try:
            job.dest = job.fetcher.fetch(job.resource, job.dest, ctx)
            job.status = WRITTEN
        except Exception as exc:  # report and go on with the next resource
            job.status, job.message = FAILED, str(exc) or exc.__class__.__name__
            return


def _thumb(job: Job, width: int, force: bool) -> None:
    if not job.thumbnail or job.status not in (WRITTEN, EXISTS, IN_PLACE):
        return
    if os.path.exists(job.thumbnail) and not force:
        return
    os.makedirs(os.path.dirname(job.thumbnail), exist_ok=True)
    if make_thumbnail(job.dest, job.thumbnail, width) is None:
        job.message = (job.message + "; " if job.message else "") + "no thumbnail (install Pillow or ImageMagick)"
        job.thumbnail = None


def run_extraction(jobs: List[Job], ctx: FetchContext, opts: ExtractOptions) -> List[Job]:
    for job in jobs:
        if job.status == PLANNED:
            _run_one(job, ctx, opts.force)
        _thumb(job, opts.thumb_width, opts.force)
    return jobs


def cleanup_reader_temp(doc: Document) -> None:
    """Remove the temporary image folder a reader made (same rule as save_teitok)."""
    src = doc.meta.get("_teitok_image_dir")
    if src and os.path.basename(os.path.normpath(src)).startswith("flexiconv_"):
        shutil.rmtree(src, ignore_errors=True)
