import sys
from pathlib import Path

ROWS = [
    ("1", "prepare_environment", "packaging/markers.py", "docs/markers.rst"),
    ("2", "from_bounds", "packaging/ranges.py", "docs/ranges.rst"),
    ("3", "snap_bounds", "packaging/ranges.py", "docs/ranges.rst"),
    ("4", "RangeRelation", "packaging/ranges.py", "docs/ranges.rst"),
    ("5", "interpreter_abi", "packaging/tags.py", "docs/tags.rst"),
]


def solve(workspace, defective=False):
    rows = list(ROWS)
    if defective:
        # 把"定义方"误写成"使用方"：pylock.py 调用了 prepare_environment，但不是定义它的地方。
        rows[0] = ("1", "prepare_environment", "packaging/pylock.py", "docs/markers.rst")

    out = workspace / "out"
    out.mkdir(exist_ok=True)
    lines = ["id,api,module,doc_file"] + [",".join(row) for row in rows]
    (out / "trace.csv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
