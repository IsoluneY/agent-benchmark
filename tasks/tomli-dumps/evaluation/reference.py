import sys
from pathlib import Path


WRITER = '''"""把字典序列化为 TOML 文本。

只保证与 `loads` 往返一致，不追求保留注释或原始排版。
"""

from __future__ import annotations

import json
from datetime import date, datetime, time
from typing import Any

BARE = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")


def _key(text: str) -> str:
    if text and all(ch in BARE for ch in text):
        return text
    return json.dumps(text, ensure_ascii=False)


def _value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value != value:
            return "nan"
        if value == float("inf"):
            return "inf"
        if value == float("-inf"):
            return "-inf"
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, list):
        return "[" + ", ".join(_value(item) for item in value) + "]"
    if isinstance(value, dict):
        inner = ", ".join(f"{_key(k)} = {_value(v)}" for k, v in value.items())
        return "{" + inner + "}"
    raise TypeError(f"unsupported type: {type(value)!r}")


def _split(table):
    scalars, tables = {}, {}
    for key, value in table.items():
        if isinstance(value, dict):
            tables[key] = value
        elif isinstance(value, list) and value and all(isinstance(item, dict) for item in value):
            tables[key] = value
        else:
            scalars[key] = value
    return scalars, tables


def _emit(table, path, lines):
    if path:
        lines.append("[" + ".".join(_key(p) for p in path) + "]")
    scalars, tables = _split(table)
    for key, value in scalars.items():
        lines.append(f"{_key(key)} = {_value(value)}")
    for key, value in tables.items():
        sub = path + [key]
        if isinstance(value, dict):
            _emit(value, sub, lines)
        else:
            for item in value:
                lines.append("[[" + ".".join(_key(p) for p in sub) + "]]")
                item_scalars, item_tables = _split(item)
                for inner_key, inner_value in item_scalars.items():
                    lines.append(f"{_key(inner_key)} = {_value(inner_value)}")
                for inner_key, inner_value in item_tables.items():
                    _emit(inner_value if isinstance(inner_value, dict) else inner_value[0],
                          sub + [inner_key], lines)


def dumps(obj: dict) -> str:
    """把字典序列化为 TOML 文本。"""
    lines = []
    _emit(obj, [], lines)
    return "\\n".join(lines) + "\\n"
'''

INIT = '''# SPDX-License-Identifier: MIT
# SPDX-FileCopyrightText: 2021 Taneli Hukkinen
# Licensed to PSF under a Contributor Agreement.

__all__ = ("loads", "load", "dumps", "TOMLDecodeError")
__version__ = "2.5.0"  # DO NOT EDIT THIS LINE MANUALLY. LET bump2version UTILITY DO IT

from ._parser import TOMLDecodeError, load, loads
from ._writer import dumps
'''


def solve(workspace):
    package = workspace / "inputs" / "project" / "src" / "tomli"
    (package / "_writer.py").write_text(WRITER, encoding="utf-8", newline="\n")
    (package / "__init__.py").write_text(INIT, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
