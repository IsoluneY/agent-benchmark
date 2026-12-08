"""参考解：parse_sdist_filename 增加必填 allow_zip 参数，并同步两处调用。"""

import sys
from pathlib import Path

UTILS_EDITS = [
    (
        "def parse_sdist_filename(filename: str) -> tuple[NormalizedName, Version]:\n",
        "def parse_sdist_filename(\n"
        "    filename: str, *, allow_zip: bool\n"
        ") -> tuple[NormalizedName, Version]:\n",
    ),
    (
        '    elif filename.endswith(".zip"):\n'
        "        file_stem = filename[: -len(\".zip\")]\n",
        '    elif filename.endswith(".zip"):\n'
        "        if not allow_zip:\n"
        "            raise InvalidSdistFilename(\n"
        '                f"Invalid sdist filename (.zip is not accepted): {filename!r}"\n'
        "            )\n"
        "        file_stem = filename[: -len(\".zip\")]\n",
    ),
]

PYLOCK_EDITS = [
    (
        "                name, version = parser(package.sdist.filename)\n",
        "                name, version = parser(package.sdist.filename, allow_zip=True)\n",
    ),
]

INDEX_EDITS = [
    (
        '        name, version = parse_sdist_filename(entry["filename"])\n',
        '        name, version = parse_sdist_filename(entry["filename"], allow_zip=False)\n',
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
        # 锁文件接受 zip；归档索引只接受 tar.gz。
        apply(package / "pylock.py", PYLOCK_EDITS)
        apply(package / "_archive_index.py", INDEX_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
