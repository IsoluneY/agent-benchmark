"""参考解：group_exceptions 增加必填参数，并同步两处调用方。"""

import sys
from pathlib import Path

ERROR_SIG_OLD = "    def group_exceptions(\n        self,\n    ) ->"
ERROR_SIG_NEW = "    def group_exceptions(\n        self, include_notes: bool,\n    ) ->"

ERROR_RETURN_OLD = "        return excs_with_notes, other_excs\n"
ERROR_RETURN_NEW = (
    "        if not include_notes:\n"
    "            return [], list(self.exceptions)\n"
    "        return excs_with_notes, other_excs\n"
)


def solve(workspace, defective=False):
    package = workspace / "inputs" / "project" / "src" / "cattrs"

    errors = package / "errors.py"
    text = errors.read_text(encoding="utf-8")
    if text.count(ERROR_SIG_OLD) != 2 or text.count(ERROR_RETURN_OLD) != 2:
        raise ValueError("group_exceptions 的定义或返回点数量不是 2")
    text = text.replace(ERROR_SIG_OLD, ERROR_SIG_NEW)
    text = text.replace(ERROR_RETURN_OLD, ERROR_RETURN_NEW)
    errors.write_text(text, encoding="utf-8", newline="\n")

    if defective:
        return

    # transform_error 按无参形式调用。
    v = package / "v.py"
    text = v.read_text(encoding="utf-8")
    old = 'getattr(exc, "group_" + "exceptions")()'
    if text.count(old) != 2:
        raise ValueError("v.py 的调用点数量不是 2")
    v.write_text(text.replace(old, 'getattr(exc, "group_" + "exceptions")(True)'),
                 encoding="utf-8", newline="\n")

    # 旧版快照读取只需要“其他错误”。
    snap = package / "_snapshot.py"
    text = snap.read_text(encoding="utf-8")
    old = "        positional, rest = getter()\n"
    if old not in text:
        raise ValueError("_snapshot.py 的调用点未找到")
    snap.write_text(text.replace(old, "        positional, rest = getter(False)\n"),
                    encoding="utf-8", newline="\n")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
