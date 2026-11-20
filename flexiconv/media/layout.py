"""Where extracted media go, and where local references are looked up.

Two layouts:

- ``FlatLayout``: everything in one folder (``-o DIR``, default
  ``./<stem>_media``), thumbnails in ``DIR/thumbnails``;
- ``TeitokLayout``: for an input inside a TEITOK project and no ``-o``, the
  project folders as TEITOK resolves them: images in
  ``Facsimile/<xmlid>/`` (``Facsimile/`` with ``--nosub``), thumbnails in
  ``Thumbnails/<xmlid>/``, audio in ``Audio/``, video in ``Video/``.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, List, Optional

from . import kinds


@dataclass
class FlatLayout:
    out_dir: str

    def dir_for(self, kind: str) -> str:
        return self.out_dir

    def thumb_dir(self) -> str:
        return os.path.join(self.out_dir, "thumbnails")

    def keeps(self, path: str) -> bool:
        return False


@dataclass
class TeitokLayout:
    root: str
    xmlid: str
    nosub: bool = False

    def _sub(self, folder: str) -> str:
        base = os.path.join(self.root, folder)
        return base if self.nosub else os.path.join(base, self.xmlid)

    def dir_for(self, kind: str) -> str:
        if kind == kinds.AUDIO:
            return os.path.join(self.root, "Audio")
        if kind == kinds.VIDEO:
            return os.path.join(self.root, "Video")
        return self._sub("Facsimile")

    def thumb_dir(self) -> str:
        return self._sub("Thumbnails")

    def keeps(self, path: str) -> bool:
        """A file already in the project's media folders is where TEITOK finds it."""
        path = os.path.realpath(path)
        for folder in ("Facsimile", "Audio", "Video"):
            base = os.path.realpath(os.path.join(self.root, folder)) + os.sep
            if path.startswith(base):
                return True
        return False


def find_teitok_project(path: str) -> Optional[str]:
    """The TEITOK project folder (holding Resources/settings.xml) above ``path``."""
    d = os.path.dirname(os.path.abspath(path))
    while d and d != os.path.dirname(d):
        if os.path.isfile(os.path.join(d, "Resources", "settings.xml")):
            return d
        d = os.path.dirname(d)
    return None


def search_dirs(input_path: str, *, image_dir: Optional[str], project: Optional[str],
                extra: List[str]) -> Dict[str, List[str]]:
    """Folders to resolve relative references in, per kind ("*" = any kind)."""
    here = os.path.dirname(os.path.abspath(input_path))
    common = [*extra, here]
    images = ([image_dir] if image_dir else []) + extra
    av = list(extra)
    if project:
        images.append(os.path.join(project, "Facsimile"))
        av += [os.path.join(project, "Audio"), os.path.join(project, "Video")]
    images.append(here)
    av.append(here)
    video = list(av)
    if project:  # TEITOK looks for video in Video/ first, then the media base (Audio/)
        video.sort(key=lambda d: 0 if d.endswith(os.sep + "Video") else 1)
    dirs = {"*": common, kinds.PAGE: images, kinds.FIGURE: images, kinds.AUDIO: av, kinds.VIDEO: video}
    return {k: [d for d in v if d and os.path.isdir(d)] for k, v in dirs.items()}
