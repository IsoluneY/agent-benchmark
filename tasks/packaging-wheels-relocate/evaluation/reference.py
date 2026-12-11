"""参考解：把 parse_wheel_filename 移到 _internal/wheels，并同步 pylock。"""

import sys
from pathlib import Path


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "packaging"
    utils = package / "utils.py"
    text = utils.read_text(encoding="utf-8")

    start = text.index("def parse_wheel_filename(")
    end = text.index("\ndef parse_sdist_filename(")
    func = text[start:end]

    internal = package / "_internal"
    internal.mkdir(exist_ok=True)
    (internal / "__init__.py").write_text('"""Internal helpers."""\n', encoding="utf-8", newline="\n")

    header = (
        '"""Wheel filename parsing."""\n\n'
        "from __future__ import annotations\n\n"
        "from typing import cast\n\n"
        "from ..tags import InvalidTag, Tag, UnsortedTagsError, parse_tag\n"
        "from ..utils import (\n"
        "    BuildTag,\n"
        "    InvalidVersion,\n"
        "    InvalidWheelFilename,\n"
        "    NormalizedName,\n"
        "    Version,\n"
        "    _build_tag_regex,\n"
        "    _wheel_name_regex,\n"
        "    canonicalize_name,\n"
        ")\n\n\n"
    )
    (internal / "wheels.py").write_text(header + func, encoding="utf-8", newline="\n")

    remaining = text[:start] + text[end + 1:]
    remaining = remaining.replace('    "parse_wheel_filename",\n', "")
    utils.write_text(remaining, encoding="utf-8", newline="\n")

    if not defective:
        pylock = package / "pylock.py"
        content = pylock.read_text(encoding="utf-8")
        content = content.replace(
            "from . import utils\n",
            "from . import utils\nfrom ._internal import wheels\n",
            1,
        )
        content = content.replace(
            'getattr(utils, "parse_%s_filename" % kind)',
            'getattr(wheels, "parse_%s_filename" % kind)',
        )
        pylock.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
