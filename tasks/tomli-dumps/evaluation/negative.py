import sys
from pathlib import Path


# 能写标量、数组和内联表，但漏掉了日期时间 —— 遇到 datetime 会写出非法 TOML。
SIMPLE = '''"""把字典序列化为 TOML 文本（未处理日期时间）。"""

from __future__ import annotations

import json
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
        return repr(value)
    if isinstance(value, str):
        return '"' + value + '"'
    if isinstance(value, list):
        return "[" + ", ".join(_value(item) for item in value) + "]"
    if isinstance(value, dict):
        inner = ", ".join(f"{_key(k)} = {_value(v)}" for k, v in value.items())
        return "{" + inner + "}"
    return str(value)


def dumps(obj: dict) -> str:
    lines = []
    for key, value in obj.items():
        lines.append(f"{_key(key)} = {_value(value)}")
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


def create_near_miss(workspace):
    package = workspace / "inputs" / "project" / "src" / "tomli"
    (package / "_writer.py").write_text(SIMPLE, encoding="utf-8", newline="\n")
    (package / "__init__.py").write_text(INIT, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    create_near_miss(Path(sys.argv[1]))
