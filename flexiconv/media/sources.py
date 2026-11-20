"""How to obtain one media resource: a registry of fetchers.

A fetcher has ``locate(res, ctx)`` (the local file it already is, or None) and
``fetch(res, dest, ctx)`` (write it to ``dest``; returns the path written, whose
extension may differ when the content type says so). ``source_of`` picks one
from ``res.attrs["source"]`` or else from the URI scheme.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from urllib.parse import unquote, urljoin, urlparse

from .. import __version__
from ..core.model import MediaResource
from . import iiif, kinds


@dataclass
class FetchContext:
    """What fetchers need besides the resource."""

    search_dirs: Dict[str, List[str]] = field(default_factory=dict)  # kind -> dirs
    dpi: int = 150
    image_format: str = "png"  # for rendered pages: png | jpeg
    iiif_size: Optional[str] = None
    download: bool = True
    timeout: float = 60.0
    user_agent: str = f"flexiconv/{__version__} (media extract)"

    def dirs_for(self, kind: str) -> List[str]:
        return self.search_dirs.get(kind) or self.search_dirs.get("*", [])


class Fetcher:
    name = ""
    remote = False

    def locate(self, res: MediaResource, ctx: FetchContext) -> Optional[str]:
        return None

    def suggest_ext(self, res: MediaResource, ctx: FetchContext) -> str:
        return os.path.splitext(kinds.ref_path(res.uri))[1].lower()

    def fetch(self, res: MediaResource, dest: str, ctx: FetchContext) -> str:
        raise NotImplementedError


class FileFetcher(Fetcher):
    """A local file: absolute, file:// or relative to the search dirs of its kind."""

    name = "file"

    def locate(self, res, ctx):
        uri = res.uri
        if uri.startswith("file://"):
            path = unquote(urlparse(uri).path)
            return path if os.path.isfile(path) else None
        path = unquote(kinds.ref_path(uri))
        if os.path.isabs(path):
            return path if os.path.isfile(path) else None
        for base in ctx.dirs_for(res.kind):
            for candidate in (os.path.join(base, path), os.path.join(base, os.path.basename(path))):
                if os.path.isfile(candidate):
                    return os.path.abspath(candidate)
                if not os.path.splitext(candidate)[1]:  # Transcriber names audio without extension
                    found = _with_media_ext(candidate, res.kind)
                    if found:
                        return os.path.abspath(found)
        return None

    def fetch(self, res, dest, ctx):
        src = self.locate(res, ctx)
        if not src:
            raise FileNotFoundError(f"not found: {res.uri}")
        shutil.copy2(src, dest)
        return dest


class HttpFetcher(Fetcher):
    """An http(s) URL; IIIF image requests get --iiif-size, an info.json is followed."""

    name = "http"
    remote = True

    def suggest_ext(self, res, ctx):
        req = iiif.parse_request(res.uri)
        if req:
            return "." + req["format"].lower().replace("jpeg", "jpg")
        return super().suggest_ext(res, ctx)

    def _get(self, url: str, ctx: FetchContext):
        request = urllib.request.Request(url, headers={"User-Agent": ctx.user_agent})
        return urllib.request.urlopen(request, timeout=ctx.timeout)  # noqa: S310 (http/https only)

    def fetch(self, res, dest, ctx):
        if not ctx.download:
            raise RuntimeError("remote media skipped (--no-download)")
        url = iiif.with_size(res.uri, ctx.iiif_size)
        for _hop in range(2):
            with self._get(url, ctx) as resp:
                ctype = (resp.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
                if "json" in ctype:
                    info = json.loads(resp.read().decode("utf-8"))
                    if not iiif.is_image_info(info):
                        raise RuntimeError(f"JSON that is not a IIIF image description: {url}")
                    nxt = iiif.image_url_from_info(info, ctx.iiif_size)
                    if not nxt:
                        raise RuntimeError(f"IIIF info.json without id: {url}")
                    url = urljoin(resp.geturl(), nxt)
                    continue
                return _write_stream(resp, dest, ctype)
        raise RuntimeError(f"no image behind {res.uri}")


class DataFetcher(Fetcher):
    """An inline data: URI (HTML/EPUB images)."""

    name = "data"

    def suggest_ext(self, res, ctx):
        return kinds.ext_for_mime(kinds.guess_mime(res.uri))

    def fetch(self, res, dest, ctx):
        header, _, payload = res.uri.partition(",")
        data = base64.b64decode(payload) if header.endswith(";base64") else unquote(payload).encode("utf-8")
        with open(dest, "wb") as f:
            f.write(data)
        return dest


class PdfPageFetcher(Fetcher):
    """One PDF page rendered with pdftoppm (``attrs["page"]``, 1-based)."""

    name = "pdf-page"

    def suggest_ext(self, res, ctx):
        return ".jpg" if ctx.image_format in ("jpg", "jpeg") else ".png"

    def fetch(self, res, dest, ctx):
        exe = shutil.which("pdftoppm")
        if not exe:
            raise RuntimeError("pdftoppm not found (install poppler-utils / poppler)")
        page = str(int(res.attrs["page"]))
        fmt = "-jpeg" if ctx.image_format in ("jpg", "jpeg") else "-png"
        with tempfile.TemporaryDirectory(prefix="flexiconv_render_") as tmp:
            prefix = os.path.join(tmp, "page")
            cmd = [exe, fmt, "-r", str(ctx.dpi), "-f", page, "-l", page, "-singlefile", res.uri, prefix]
            done = subprocess.run(cmd, capture_output=True, check=False)
            produced = [os.path.join(tmp, f) for f in os.listdir(tmp)]
            if done.returncode != 0 or not produced:
                err = (done.stderr or b"").decode("utf-8", "replace").strip()
                raise RuntimeError(f"pdftoppm failed on page {page}" + (f": {err}" if err else ""))
            shutil.move(produced[0], dest)
        return dest


FETCHERS: Dict[str, Fetcher] = {}


def register_fetcher(fetcher: Fetcher, *names: str) -> None:
    for name in (fetcher.name, *names):
        FETCHERS[name] = fetcher


register_fetcher(FileFetcher())
register_fetcher(HttpFetcher(), "https")
register_fetcher(DataFetcher())
register_fetcher(PdfPageFetcher())


def source_of(res: MediaResource) -> Fetcher:
    name = res.attrs.get("source")
    if not name:
        scheme = urlparse(res.uri).scheme.lower() if ":" in res.uri else ""
        name = scheme if scheme in FETCHERS and scheme != "file" else "file"
    try:
        return FETCHERS[name]
    except KeyError:
        raise ValueError(f"no fetcher for source '{name}' ({res.uri})") from None


_MEDIA_EXTS = {
    kinds.AUDIO: (".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a"),
    kinds.VIDEO: (".mp4", ".webm", ".mov", ".mpg", ".mkv"),
}


def _with_media_ext(stem: str, kind: str) -> Optional[str]:
    for ext in _MEDIA_EXTS.get(kind, ()):
        if os.path.isfile(stem + ext):
            return stem + ext
    return None


def _write_stream(resp, dest: str, ctype: str) -> str:
    root, ext = os.path.splitext(dest)
    if not ext:
        dest = root + (kinds.ext_for_mime(ctype) or ".bin")
    fd, tmp = tempfile.mkstemp(prefix=".flexiconv_dl_", dir=os.path.dirname(dest) or ".")
    try:
        with os.fdopen(fd, "wb") as out:
            shutil.copyfileobj(resp, out)
        os.replace(tmp, dest)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise
    return dest
