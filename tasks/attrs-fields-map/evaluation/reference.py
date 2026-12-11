"""参考解：fields_dict 返回 FieldMap，并同步旧布局记录的比较。"""

import sys
from pathlib import Path

MAKE_EDITS = [
    (
        "from collections.abc import Callable, Mapping\n",
        "from collections.abc import Callable, Mapping\nfrom dataclasses import dataclass\n",
    ),
    (
        "def fields_dict(cls):\n",
        "@dataclass(frozen=True)\n"
        "class FieldMap:\n"
        '    """Field lookup plus the declaration order."""\n\n'
        "    by_name: Mapping[str, Any]\n"
        "    order: list\n\n\n"
        "def fields_dict(cls):\n",
    ),
    (
        "    return {a.name: a for a in attrs}\n",
        "    names = [a.name for a in attrs]\n"
        "    return FieldMap(by_name={a.name: a for a in attrs}, order=names)\n",
    ),
]

INIT_EDITS = [
    ("    fields_dict,\n", "    FieldMap,\n    fields_dict,\n"),
    ('    "fields_dict",\n', '    "FieldMap",\n    "fields_dict",\n'),
]

OLD_EDITS = [
    ("    return [name for name in current]\n", "    return list(current.order)\n"),
]


def apply(path, edits):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if old not in text:
            raise ValueError(f"未找到待替换片段: {old[:60]!r}")
        text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8", newline="\n")


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "attr"
    apply(package / "_make.py", MAKE_EDITS)
    apply(package / "__init__.py", INIT_EDITS)
    if not defective:
        apply(package / "_internal" / "legacy" / "_layout.py", OLD_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
