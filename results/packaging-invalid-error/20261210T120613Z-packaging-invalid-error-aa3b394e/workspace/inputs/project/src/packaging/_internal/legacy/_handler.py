"""Import helper kept for older archive layouts.

The importer skips wheels whose names cannot be parsed; anything else is
treated as a real failure and re-raised.
"""

from ...utils import InvalidWheelFilename, parse_wheel_filename


def probe(name):
    """Return ``"skipped"`` for unparsable names and ``"ok"`` otherwise."""
    try:
        parse_wheel_filename(name)
    except InvalidWheelFilename:
        return "skipped"
    return "ok"
