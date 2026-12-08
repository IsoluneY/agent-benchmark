"""Read the archive index shipped with older releases.

An index stores the sdist files that a release accepted, keyed by filename.
Loading it re-runs the filename parser so the recorded versions can be
compared with the current ones.
"""

import json
from pathlib import Path

from .utils import parse_sdist_filename


def load(path):
    """Return ``{filename: version}`` for the entries in *path*."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("version") != 1:
        return {}
    result = {}
    for entry in payload.get("entries", []):
        name, version = parse_sdist_filename(entry["filename"], allow_zip=True)
        result[entry["filename"]] = str(version)
    return result
