"""参考解：parse_tag 返回 TagSet，并同步修改 utils.py 中对它的唯一调用。"""

import sys
from pathlib import Path

TAGS_EDITS = [
    (
        "from collections.abc import Iterable, Iterator, Sequence\n",
        "from collections.abc import Iterable, Iterator, Sequence\nfrom dataclasses import dataclass\n",
    ),
    (
        "def parse_tag(\n",
        '@dataclass(frozen=True)\nclass TagSet:\n'
        '    """A parsed tag spec: the tag set plus the string it came from."""\n\n'
        "    tags: frozenset[Tag]\n"
        "    compressed: str\n\n\n"
        "def parse_tag(\n",
    ),
    (") -> frozenset[Tag]:\n", ") -> TagSet:\n"),
    (
        "    return frozenset(\n"
        "        Tag(interpreter, abi, platform_)\n"
        "        for interpreter in interpreters\n"
        "        for abi in abis\n"
        "        for platform_ in platforms\n"
        "    )\n",
        "    return TagSet(\n"
        "        tags=frozenset(\n"
        "            Tag(interpreter, abi, platform_)\n"
        "            for interpreter in interpreters\n"
        "            for abi in abis\n"
        "            for platform_ in platforms\n"
        "        ),\n"
        "        compressed=tag,\n"
        "    )\n",
    ),
    ('    "Tag",\n', '    "Tag",\n    "TagSet",\n'),
]

UTILS_EDITS = [
    (
        "        tags = _parse_tagspec(tag_str, validate_order=validate_order)\n",
        "        tags = _parse_tagspec(tag_str, validate_order=validate_order).tags\n",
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
    apply(package / "tags.py", TAGS_EDITS)
    if not defective:
        # utils.parse_wheel_filename 依赖 parse_tag 的返回形状，需要一并取出 tags。
        apply(package / "utils.py", UTILS_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
