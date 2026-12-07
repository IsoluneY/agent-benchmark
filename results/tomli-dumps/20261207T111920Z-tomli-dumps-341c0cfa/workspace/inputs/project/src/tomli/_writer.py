# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2021 Taneli Hukkinen
# Licensed to PSF under a Contributor Agreement.

"""Minimal TOML serializer.

The serializer is intentionally simple. It accepts the data model produced by
:func:`tomli.loads` (``dict``, ``list``, ``str``, ``int``, ``float``,
``bool`` and the ``datetime`` types) and produces TOML that this same parser
can read back. Dictionaries are written as ``[table]`` sections where possible
and as inline tables when they appear inside an array (or inside another
inline table). Lists whose elements are all dictionaries are written using the
``[[array-of-tables]]`` syntax.
"""

from __future__ import annotations

import datetime
import math
from decimal import Decimal

TYPE_CHECKING = False
if TYPE_CHECKING:
    from typing import Any, Final

__all__ = ("dumps",)

# Simple one-character escapes for the characters that TOML gives a short
# escape sequence to. Everything else below U+0020 (and U+007F) is escaped
# using \uXXXX.
_ESCAPES: Final = {
    '"': '\\"',
    "\\": "\\\\",
    "\b": "\\b",
    "\t": "\\t",
    "\n": "\\n",
    "\f": "\\f",
    "\r": "\\r",
}

# Characters that may appear in a bare (unquoted) key.
_BARE_KEY_CHARS: Final = frozenset(
    "abcdefghijklmnopqrstuvwxyz" "ABCDEFGHIJKLMNOPQRSTUVWXYZ" "0123456789-_"
)


def dumps(obj: dict[str, Any]) -> str:
    """Serialize a dictionary to a TOML string.

    The result is valid TOML and, for objects produced by :func:`tomli.loads`,
    ``loads(dumps(obj))`` equals ``obj``.
    """
    if not isinstance(obj, dict):
        raise TypeError(
            f"Expected dict object, not '{type(obj).__qualname__}'"
        )

    lines: list[str] = []
    _write_table(obj, (), lines, emit_header=False)
    if not lines:
        return ""
    return "\n".join(lines) + "\n"


def _is_array_of_tables(value: Any) -> bool:
    return (
        isinstance(value, list)
        and len(value) > 0
        and all(isinstance(item, dict) for item in value)
    )


def _format_header(path: tuple[str, ...]) -> str:
    return ".".join(_format_key(part) for part in path)


def _write_table(
    table: dict[str, Any],
    path: tuple[str, ...],
    lines: list[str],
    *,
    emit_header: bool,
    array: bool = False,
) -> None:
    if emit_header:
        header = _format_header(path)
        lines.append(f"[[{header}]]" if array else f"[{header}]")

    # Key/value pairs must be written before any sub-table headers, otherwise
    # the sub-table would capture them.
    nested: list[tuple[tuple[str, ...], Any, bool]] = []
    for key, value in table.items():
        full_path = path + (key,)
        if isinstance(value, dict):
            nested.append((full_path, value, False))
        elif _is_array_of_tables(value):
            nested.append((full_path, value, True))
        else:
            lines.append(f"{_format_key(key)} = {_format_value(value)}")

    for full_path, value, is_array in nested:
        if is_array:
            for item in value:
                _write_table(item, full_path, lines, emit_header=True, array=True)
        else:
            _write_table(value, full_path, lines, emit_header=True)


def _format_key(key: Any) -> str:
    if not isinstance(key, str):
        raise TypeError(
            f"TOML keys must be strings, not '{type(key).__qualname__}'"
        )
    if key and _BARE_KEY_CHARS.issuperset(key):
        return key
    # Quote anything that is not a bare key: this handles empty keys, dots,
    # spaces and any other character without special cases.
    return _format_string(key)


def _format_value(value: Any) -> str:
    # bool must be checked before int, as bool is a subclass of int.
    if isinstance(value, str):
        return _format_string(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return _format_float(value)
    if isinstance(value, Decimal):
        return _format_decimal(value)
    if isinstance(value, datetime.datetime):
        return _format_datetime(value)
    if isinstance(value, datetime.date):
        return value.isoformat()
    if isinstance(value, datetime.time):
        return _format_time(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_format_value(item) for item in value) + "]"
    if isinstance(value, dict):
        return _format_inline_table(value)
    raise TypeError(
        f"Unsupported type for TOML serialization: '{type(value).__qualname__}'"
    )


def _format_string(value: str) -> str:
    result = ['"']
    for char in value:
        escape = _ESCAPES.get(char)
        if escape is not None:
            result.append(escape)
            continue
        codepoint = ord(char)
        if codepoint < 0x20 or codepoint == 0x7F:
            result.append(f"\\u{codepoint:04X}")
        elif 0xD800 <= codepoint <= 0xDFFF:
            raise ValueError(
                "Cannot serialize a string containing a lone surrogate"
                f" (U+{codepoint:04X}) to TOML"
            )
        else:
            result.append(char)
    result.append('"')
    return "".join(result)


def _format_float(value: float) -> str:
    if math.isnan(value):
        return "-nan" if math.copysign(1.0, value) < 0 else "nan"
    if math.isinf(value):
        return "-inf" if value < 0 else "inf"
    as_str = repr(float(value))
    # repr() of a finite float always contains "." or an exponent.
    if "." not in as_str and "e" not in as_str and "E" not in as_str:
        as_str += ".0"
    return as_str


def _format_decimal(value: Decimal) -> str:
    if value.is_nan():
        return "-nan" if str(value).startswith("-") else "nan"
    if value.is_infinite():
        return "-inf" if value.is_signed() else "inf"
    as_str = str(value)
    if "." not in as_str and "e" not in as_str and "E" not in as_str:
        as_str += ".0"
    return as_str


def _format_datetime(value: datetime.datetime) -> str:
    # Parsed datetimes always have a fixed offset or no tzinfo, so a plain
    # isoformat() produces a TOML-compatible literal.
    return value.isoformat(sep="T")


def _format_time(value: datetime.time) -> str:
    if value.tzinfo is not None:
        # TOML only supports local times, not times with an offset.
        raise ValueError("TOML cannot represent a time with a timezone offset")
    return value.isoformat()


def _format_inline_table(table: dict[str, Any]) -> str:
    items = ", ".join(
        f"{_format_key(key)} = {_format_value(value)}"
        for key, value in table.items()
    )
    return "{" + items + "}"
