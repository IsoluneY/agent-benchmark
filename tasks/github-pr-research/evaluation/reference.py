import json
import sys
from pathlib import Path

EXPECTED = {
    "pr": 1473,
    "title": "feat(ranges): add VersionRange.relation and RangeRelation",
    "files": [
        "docs/ranges.rst",
        "src/packaging/ranges.py",
        "tests/property/test_ranges_set_relations.py",
        "tests/test_ranges.py",
    ],
}


def solve(workspace, defective=False):
    report = dict(EXPECTED)
    if defective:
        # 漏掉 property 目录下的那个测试文件：只看了 tests/ 顶层就会这样。
        report["files"] = [f for f in EXPECTED["files"] if "property" not in f]

    out = workspace / "out"
    out.mkdir(exist_ok=True)
    (out / "pr.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n",
    )


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
