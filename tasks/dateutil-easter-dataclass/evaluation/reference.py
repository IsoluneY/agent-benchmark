"""参考解：easter 返回 EasterDate，并让 rrule 的复活节偏移继续取到日期。"""

import sys
from pathlib import Path

EASTER_EDITS = [
    ("import datetime\n", "import datetime\nfrom typing import NamedTuple\n"),
    (
        '__all__ = ["easter", "EASTER_JULIAN", "EASTER_ORTHODOX", "EASTER_WESTERN"]\n',
        '__all__ = ["easter", "EasterDate", "EASTER_JULIAN", "EASTER_ORTHODOX", "EASTER_WESTERN"]\n',
    ),
    (
        "def easter(year, method=EASTER_WESTERN):\n",
        "class EasterDate(NamedTuple):\n"
        '    """The date of Easter plus the calendar method used for it."""\n\n'
        "    date: datetime.date\n"
        "    method: int\n\n\n"
        "def easter(year, method=EASTER_WESTERN):\n",
    ),
    (
        "    return datetime.date(int(y), int(m), int(d))\n",
        "    return EasterDate(date=datetime.date(int(y), int(m), int(d)), method=method)\n",
    ),
]

RRULE_EDITS = [
    (
        '    return getattr(module, "eas" + "ter")(year)\n',
        '    return getattr(module, "eas" + "ter")(year).date\n',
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
    package = workspace / "inputs" / "project" / "src" / "dateutil"
    apply(package / "easter.py", EASTER_EDITS)
    if not defective:
        # rrule 的复活节偏移直接拿日期做序数运算，需要取 .date。
        apply(package / "rrule.py", RRULE_EDITS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
