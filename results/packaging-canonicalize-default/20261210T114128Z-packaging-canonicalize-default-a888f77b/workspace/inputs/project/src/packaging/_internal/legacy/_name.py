"""Normalize names recorded by earlier reports.

The reports contain names that were never validated, so normalization must not
start rejecting them.
"""

from ...utils import canonicalize_name


def normalize(raw: str) -> str:
    return canonicalize_name(raw, validate=False)
