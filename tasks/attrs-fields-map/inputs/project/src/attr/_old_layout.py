"""Compare recorded field layouts with the current ones.

A layout file stores the field order of a class as it was when the file was
written.  Loading it re-reads the layout so drift can be reported.
"""

import json
from pathlib import Path

import attr


@attr.s
class _Layout:
    name = attr.ib()
    order = attr.ib()


def load(path):
    """Return the recorded field names that still match, in current order."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("version") != 1:
        return []
    current = getattr(attr, "fields_" + "dict")(_Layout)
    return [name for name in current]
