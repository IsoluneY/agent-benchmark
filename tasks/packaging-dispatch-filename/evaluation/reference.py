"""参考解：引入 WheelFilename，并修改 pylock.py 中通过动态查找使用它的三处调用。"""

import sys
from pathlib import Path

UTILS_EDITS = [
    (
        "from typing import NewType, cast\n",
        "from dataclasses import dataclass\nfrom typing import NewType, cast\n",
    ),
    (
        "def parse_wheel_filename(\n",
        "@dataclass(frozen=True)\n"
        "class WheelFilename:\n"
        '    """Parsed components of a wheel filename."""\n\n'
        "    name: NormalizedName\n"
        "    version: Version\n"
        "    build: BuildTag\n"
        "    tags: frozenset[Tag]\n\n\n"
        "def parse_wheel_filename(\n",
    ),
    (
        ") -> tuple[NormalizedName, Version, BuildTag, frozenset[Tag]]:\n",
        ") -> WheelFilename:\n",
    ),
    (
        "    return (name, version, build, tags)\n",
        "    return WheelFilename(name, version, build, tags)\n",
    ),
    (
        '    "parse_wheel_filename",\n]',
        '    "parse_wheel_filename",\n    "WheelFilename",\n]',
    ),
]

PYLOCK_EDITS = [
    (
        '                name, version, *_ = _parse_distribution_filename("wheel", wheel.filename)\n',
        '                parsed = _parse_distribution_filename("wheel", wheel.filename)\n'
        "                name, version = parsed.name, parsed.version\n",
    ),
    (
        # sdist 的解析函数没有改，仍然返回元组，这一处保持原样即可。
        '(wheel, _parse_distribution_filename("wheel", wheel.filename)[-1])',
        '(wheel, _parse_distribution_filename("wheel", wheel.filename).tags)',
    ),
]


def apply(path, edits):
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        if old not in text:
            raise ValueError(f"未找到待替换片段: {old[:50]!r}")
        text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8", newline="\n")


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "packaging"
    apply(package / "utils.py", UTILS_EDITS)
    if not defective:
        apply(package / "pylock.py", PYLOCK_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
