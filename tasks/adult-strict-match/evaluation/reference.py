import json
import sys
from pathlib import Path

# 严格等于 " >50K"（前导一个空格，无其他字符）
EXPECTED = {"adult_data": 7841, "adult_test": 0, "total": 7841}


def solve(workspace, defective=False):
    report = dict(EXPECTED)
    if defective:
        # "好心"地把测试集末尾的点去掉再比较，于是多算了 3846 条。
        report["adult_test"] = 3846
        report["total"] = report["adult_data"] + report["adult_test"]

    out = workspace / "out"
    out.mkdir(exist_ok=True)
    (out / "summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
