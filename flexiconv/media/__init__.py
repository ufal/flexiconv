"""Media extraction from the pivot Document.

Readers keep the media a document carries or refers to; this package turns that
into files, independent of the input format:

- ``collect``  — list the media of a Document (registry of harvesters);
- ``sources``  — obtain one resource (registry of fetchers: file, http/IIIF,
  data URI, PDF page render);
- ``naming`` / ``layout`` — where each file goes;
- ``thumbs``   — optional thumbnails;
- ``extract``  — plan and run an extraction;
- ``cli``      — ``flexiconv extract``.
"""

from .collect import collect_media
from .extract import ExtractOptions, Job, plan_extraction, run_extraction

__all__ = ["collect_media", "ExtractOptions", "Job", "plan_extraction", "run_extraction"]
