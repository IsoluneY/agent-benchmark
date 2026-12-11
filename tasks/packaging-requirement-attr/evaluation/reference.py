"""参考解：name 改名为 project_name，并同步内部读取器。"""

import sys
from pathlib import Path


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "packaging"

    requirements = package / "requirements.py"
    text = requirements.read_text(encoding="utf-8").replace("\r\n", "\n")
    text = text.replace("__slots__ = (\"extras\", \"marker\", \"name\", \"specifier\", \"url\")", "__slots__ = (\"extras\", \"marker\", \"project_name\", \"specifier\", \"url\")")
    if text.count("self.name") != 6:
        raise ValueError("self.name 出现次数不是 6")
    text = text.replace("self.name", "self.project_name")
    text = text.replace("tmp.name", "tmp.project_name")
    requirements.write_text(text, encoding="utf-8", newline="\n")

    if not defective:
        reader = package / "_internal" / "legacy" / "_requirement.py"
        content = reader.read_text(encoding="utf-8").replace("\r\n", "\n")
        content = content.replace("Requirement(text).name", "Requirement(text).project_name")
        reader.write_text(content, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
