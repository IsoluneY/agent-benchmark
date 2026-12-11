"""参考解：include_subclasses 增加必填 require_children，并同步旧树恢复。"""

import sys
from pathlib import Path

SUBCLASS_EDITS = [
    (
        "    overrides: dict[str, AttributeOverride] | None = None,\n) -> None:\n",
        "    overrides: dict[str, AttributeOverride] | None = None,\n"
        "    *,\n"
        "    require_children: bool,\n"
        ") -> None:\n",
    ),
    (
        "    collect()\n    if subclasses is not None:\n",
        "    collect()\n"
        "    if require_children and not (subclasses or cl.__subclasses__()):\n"
        "        raise ValueError(f\"{cl!r} has no subclasses\")\n"
        "    if subclasses is not None:\n",
    ),
]

OLD_EDITS = [
    (
        "    include_subclasses(base, converter)\n",
        "    include_subclasses(base, converter, require_children=False)\n",
    ),
]


def apply(path, edits):
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    for old, new in edits:
        if old not in text:
            raise ValueError(f"未找到待替换片段: {old[:60]!r}")
        text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8", newline="\n")


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "cattrs" / "strategies"
    apply(package / "_subclasses.py", SUBCLASS_EDITS)
    if not defective:
        apply(workspace / "inputs" / "project" / "src" / "cattrs" / "_internal" / "legacy" / "_tree.py", OLD_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
