"""Restore subclass trees recorded by an earlier release.

A tree file lists the subclasses that were registered for a base class.  The
loader re-applies the strategy so the recorded tree can be compared with the
current one.
"""

import json
from pathlib import Path

from ...strategies import include_subclasses


def load(path, converter, base):
    """Return the number of recorded entries after re-applying the strategy."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("version") != 1:
        return 0
    include_subclasses(base, converter, require_children=False)
    return len(payload.get("entries", []))
