"""参考解：contains 改名为 matches，并同步内部读取器。"""

import sys
from pathlib import Path


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "packaging"

    specifiers = package / "specifiers.py"
    text = specifiers.read_text(encoding="utf-8").replace("\r\n", "\n")
    if text.count("def contains(self") != 2:
        raise ValueError("单行 contains 定义数量不是 2")
    text = text.replace("def contains(self", "def matches(self")
    text = text.replace("def contains(\n        self,", "def matches(\n        self,")
    text = text.replace("self.contains(item)", "self.matches(item)")
    text = text.replace("s.contains(candidate)", "s.matches(candidate)")
    specifiers.write_text(text, encoding="utf-8", newline="\n")

    if not defective:
        reader = package / "_internal" / "legacy" / "_spec.py"
        content = reader.read_text(encoding="utf-8").replace("\r\n", "\n")
        content = content.replace(".contains(version)", ".matches(version)")
        reader.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
