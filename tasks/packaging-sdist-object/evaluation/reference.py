"""参考解：parse_sdist_filename 返回 SdistFilename，并同步 pylock 的取用。"""

import sys
from pathlib import Path

UTILS_EDITS = [
    ("import re\nfrom typing import NewType, cast\n",
     "import re\nfrom dataclasses import dataclass\nfrom typing import NewType, cast\n"),
    (
        '    "NormalizedName",\n',
        '    "NormalizedName",\n    "SdistFilename",\n',
    ),
    (
        "def parse_sdist_filename(filename: str) -> tuple[NormalizedName, Version]:\n",
        "@dataclass(frozen=True)\n"
        "class SdistFilename:\n"
        '    """The normalized name and version parsed from an sdist filename."""\n\n'
        "    name: NormalizedName\n"
        "    version: Version\n"
        "    original: str\n\n\n"
        "def parse_sdist_filename(filename: str) -> SdistFilename:\n",
    ),
    (
        "    return (name, version)\n",
        "    return SdistFilename(name=name, version=version, original=filename)\n",
    ),
]

PYLOCK_EDITS = [
    (
        "                name, version = parser(package.sdist.filename)\n",
        "                parsed = parser(package.sdist.filename)\n"
        "                name, version = parsed.name, parsed.version\n",
    ),
]


def apply(path, edits):
    text = path.read_text(encoding="utf-8")
    for old, new in edits:
        if old not in text:
            raise ValueError(f"未找到待替换片段: {old[:60]!r}")
        text = text.replace(old, new, 1)
    path.write_text(text, encoding="utf-8", newline="\n")


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "packaging"
    apply(package / "utils.py", UTILS_EDITS)
    if not defective:
        # pylock 仍按二元组解包 sdist 解析结果。
        apply(package / "pylock.py", PYLOCK_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
