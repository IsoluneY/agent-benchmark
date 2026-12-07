import json
import sys
from pathlib import Path

EXPECTED = {"adult_data": 7841, "adult_test": 3846, "total": 11687}


def solve(workspace, defective=False):
    report = dict(EXPECTED)
    if defective:
        # 分文件都对，但合计忘了加上测试集。
        report["total"] = report["adult_data"]

    out = workspace / "out"
    out.mkdir(exist_ok=True)
    (out / "summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
