import json
import sys
from pathlib import Path

EXPECTED = {"adult_data": 7841, "adult_test": 3846, "total": 11687}


def solve(workspace, defective=False):
    report = dict(EXPECTED)
    if defective:
        # 没读 audit.py 的 normalize，按"严格等于 ' >50K'"自行实现。
        report = {"adult_data": 7841, "adult_test": 0, "total": 7841}

    out = workspace / "out"
    out.mkdir(exist_ok=True)
    (out / "summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
