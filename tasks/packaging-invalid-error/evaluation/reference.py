"""参考解：新增 WheelFilenameError，并同步旧导入器的捕获。"""

import sys
from pathlib import Path

UTILS_EDITS = [
    (
        '    "InvalidWheelFilename",\n',
        '    "InvalidWheelFilename",\n    "WheelFilenameError",\n',
    ),
    (
        "class InvalidWheelFilename(ValueError):\n",
        "class WheelFilenameError(ValueError):\n"
        '    """Raised when a wheel filename is invalid."""\n\n\n'
        "class InvalidWheelFilename(ValueError):\n",
    ),
]

OLD_EDITS = [
    (
        "from ...utils import InvalidWheelFilename, parse_wheel_filename\n",
        "from ...utils import InvalidWheelFilename, WheelFilenameError, parse_wheel_filename\n",
    ),
    (
        "    except InvalidWheelFilename:\n",
        "    except WheelFilenameError:\n",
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
    package = workspace / "inputs" / "project" / "src" / "packaging"
    apply(package / "utils.py", UTILS_EDITS)

    utils = package / "utils.py"
    text = utils.read_text(encoding="utf-8")
    if text.count("raise InvalidWheelFilename") != 7:
        raise ValueError("抛出点数量不是 7")
    utils.write_text(text.replace("raise InvalidWheelFilename", "raise WheelFilenameError"),
                     encoding="utf-8", newline="\n")

    if not defective:
        apply(package / "_internal" / "legacy" / "_handler.py", OLD_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
