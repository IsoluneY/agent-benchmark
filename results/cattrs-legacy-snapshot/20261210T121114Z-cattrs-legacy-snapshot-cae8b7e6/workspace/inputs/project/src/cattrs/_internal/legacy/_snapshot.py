"""Read validation snapshots written by earlier releases.

A snapshot stores one entry per failed conversion.  Loading it re-creates a
validation error so the recorded grouping can be compared with the current
one; the counts are what the release check reports.
"""

import json
from pathlib import Path

from ...errors import IterableValidationError


def load(path):
    """Return ``{message: (positional, rest)}`` for the entries in *path*."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("version") != 1:
        return {}
    counts = {}
    for entry in payload.get("entries", []):
        error = IterableValidationError(
            entry["message"], [ValueError(entry["value"])], list
        )
        getter = error.group_exceptions
        positional, rest = getter(include_notes=True)
        counts[entry["message"]] = (len(positional), len(rest))
    return counts
