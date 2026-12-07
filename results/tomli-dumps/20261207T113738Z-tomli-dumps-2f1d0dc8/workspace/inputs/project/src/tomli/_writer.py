# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2021 Taneli Hukkinen
# Licensed to PSF under a Contributor Agreement.

"""Serialize Python objects to TOML.

The writer is intentionally small. Its main guarantee is round-tripping:
for any TOML document ``text``, the document ``dumps(loads(text))`` must be
valid TOML that parses back into a dict equal to ``loads(text)``.

Nested tables are written as ``[table]`` sections and lists whose items are
all tables are written as ``[[array.of.tables]]``. Everything that cannot be
expressed that way (e.g. a table nested inside an array) is written as an
inline table/array instead.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal
import math

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import Any, Final

# Characters that may appear in a bare (unquoted) key.
BARE_KEY_CHARS: Final = frozenset(
    "abcdefghijklmnopqrstuvwxyz" "ABCDEFGHIJKLMNOPQRSTUVWXYZ" "0123456789" "-_"
)

# Escapes accepted by the parser for basic strings. Everything else that
# cannot be written verbatim is escaped with \uXXXX.
_ESCAPE_REPLACEMENTS: Final = {
    "\\": "\\\\",
    '"': '\\"',
    "\u0008": "\\b",  # backspace
    "\u0009": "\\t",  # tab
    "\u000a": "\\n",  # linefeed
    "\u000c": "\\f",  # form feed
    "\u000d": "\\r",  # carriage return
}


def dumps(__obj: dict[str, Any]) -> str:
    """Serialize a dict to a TOML string.

    Raises TypeError if the object is not a dict or contains values that
    have no TOML representation.
    """
    if not isinstance(__obj, dict):
        raise TypeError(f"Expected dict object, not '{type(__obj).__qualname__}'")
    out: list[str] = []
    _serialize_table(__obj, (), out, is_aot_item=False)
    return "".join(out)


def _serialize_table(
    table: dict[str, Any],
    path: tuple[str, ...],
    out: list[str],
    *,
    is_aot_item: bool,
) -> None:
    """Serialize ``table`` at ``path`` into ``out``.

    ``is_aot_item`` selects between ``[path]`` and ``[[path]]`` headers.
    """
    if path:
        key = _format_key(path)
        _append_header(out, f"[[{key}]]" if is_aot_item else f"[{key}]")

    subtables: list[tuple[str, Any]] = []
    for key, value in table.items():
        if isinstance(value, dict) or _is_array_of_tables(value):
            subtables.append((key, value))
            continue
        out.append(f"{_format_key((key,))} = {_format_value(value)}\n")

    # Subtables must be written after all key/value pairs of this table.
    for key, value in subtables:
        child_path = path + (key,)
        if isinstance(value, dict):
            _serialize_table(value, child_path, out, is_aot_item=False)
        else:
            # ``_is_array_of_tables`` guarantees non-empty list of dicts.
            for item in value:
                _serialize_table(item, child_path, out, is_aot_item=True)


def _append_header(out: list[str], header: str) -> None:
    # A blank line keeps headers visually separated. It is optional TOML,
    # but never changes the parsed result.
    if out:
        out.append("\n")
    out.append(header + "\n")


def _is_array_of_tables(value: Any) -> bool:
    return (
        isinstance(value, list)
        and bool(value)
        and all(isinstance(item, dict) for item in value)
    )


def _format_key(key: tuple[str, ...]) -> str:
    return ".".join(_format_key_part(part) for part in key)


def _format_key_part(part: str) -> str:
    if part and BARE_KEY_CHARS.issuperset(part):
        return part
    return f'"{_escape_basic_string(part)}"'


def _escape_basic_string(value: str) -> str:
    result: list[str] = []
    for char in value:
        replacement = _ESCAPE_REPLACEMENTS.get(char)
        if replacement is not None:
            result.append(replacement)
            continue
        codepoint = ord(char)
        if codepoint < 0x20 or codepoint == 0x7F:
            result.append(f"\\u{codepoint:04X}")
        else:
            result.append(char)
    return "".join(result)


def _format_value(value: Any) -> str:
    """Return the inline (single line) TOML representation of ``value``."""
    # bool must be checked before int, datetime before date.
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return f'"{_escape_basic_string(value)}"'
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return _format_float(value)
    if isinstance(value, Decimal):
        return _format_decimal(value)
    if isinstance(value, datetime):
        return _format_date(value) + "T" + _format_time(value) + _format_offset(value)
    if isinstance(value, date):
        return _format_date(value)
    if isinstance(value, time):
        return _format_time(value)
    if isinstance(value, list):
        return "[" + ", ".join(_format_value(item) for item in value) + "]"
    if isinstance(value, dict):
        items = (
            f"{_format_key((key,))} = {_format_value(item)}"
            for key, item in value.items()
        )
        return "{" + ", ".join(items) + "}"
    raise TypeError(
        f"Object of type '{type(value).__qualname__}' is not TOML serializable"
    )


def _format_float(value: float) -> str:
    if math.isnan(value):
        return "nan"
    if math.isinf(value):
        return "inf" if value > 0 else "-inf"
    # repr() is the shortest string that round-trips to the same float and
    # always contains a '.' or an exponent (so it never parses as an int).
    return repr(value)


def _format_decimal(value: Decimal) -> str:
    if value.is_nan():
        return "nan"
    if value.is_infinite():
        return "inf" if value > 0 else "-inf"
    text = str(value)
    if "e" not in text.lower() and "." not in text:
        # Make sure the value is parsed back as a float, not an int.
        text += ".0"
    return text


def _format_date(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}-{value.day:02d}"


def _format_time(value: time) -> str:
    text = f"{value.hour:02d}:{value.minute:02d}:{value.second:02d}"
    if value.microsecond:
        text += f".{value.microsecond:06d}"
    return text


def _format_offset(value: datetime) -> str:
    offset = value.utcoffset()
    if offset is None:
        return ""
    if not isinstance(offset, timedelta):
        raise TypeError("utcoffset() must return a datetime.timedelta or None")
    if offset.microseconds:
        raise ValueError("UTC offset with microseconds has no TOML representation")
    total_seconds = offset.days * 86400 + offset.seconds
    if total_seconds == 0:
        return "Z"
    sign = "+" if total_seconds > 0 else "-"
    total_seconds = abs(total_seconds)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if seconds or hours > 23:
        raise ValueError("UTC offset has no TOML representation")
    return f"{sign}{hours:02d}:{minutes:02d}"
