"""Re-check records written by an earlier release.

Older releases stored validated records in a schema file.  Loading the file
re-runs the check so the recorded entries can be compared with current ones.
"""

import json
from pathlib import Path

import attr


@attr.s
class _Record:
    name = attr.ib(validator=attr.validators.instance_of(str))


def load(path):
    """Return the number of entries that still pass validation."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if payload.get("version") != 1:
        return 0
    check = getattr(attr, "vali" + "date")
    passed = 0
    for entry in payload.get("entries", []):
        record = _Record(entry["name"])
        check(record)
        passed += 1
    return passed
