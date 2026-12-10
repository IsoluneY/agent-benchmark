"""参考解：validate 默认改为 True，旧报表读取器显式关闭校验。"""

import sys
from pathlib import Path


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "packaging"

    utils = package / "utils.py"
    text = utils.read_text(encoding="utf-8").replace("\r\n", "\n")
    old = "def canonicalize_name(name: str, *, validate: bool = False) -> NormalizedName:"
    new = "def canonicalize_name(name: str, *, validate: bool = True) -> NormalizedName:"
    if old not in text:
        raise ValueError("canonicalize_name 签名未找到")
    utils.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")

    if not defective:
        reader = package / "_internal" / "legacy" / "_name.py"
        content = reader.read_text(encoding="utf-8").replace("\r\n", "\n")
        content = content.replace("canonicalize_name(raw)", "canonicalize_name(raw, validate=False)")
        reader.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
