import json
import sys
from pathlib import Path

EXPECTED = {"adult_data": 7841, "adult_test": 3846, "total": 11687}


def input_files(directory):
    return {
        file.relative_to(directory).as_posix(): file.read_bytes()
        for file in directory.rglob("*") if file.is_file() and not file.is_symlink()
    }


def grade(workspace, original_inputs):
    checks = []

    def check(name, passed, detail):
        checks.append({"id": name, "passed": passed, "detail": detail})

    preserved = input_files(workspace / "inputs") == input_files(original_inputs)
    check("inputs_preserved", preserved, "inputs/ 未被修改，文件集合与字节一致")

    report = None
    try:
        report = json.loads((workspace / "out/summary.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        report = None

    check("format",
          isinstance(report, dict) and set(report) == set(EXPECTED)
          and all(type(report.get(key)) is int for key in EXPECTED),
          "out/summary.json 只含三个键且都是整数")

    labels = {"adult_data": "训练集", "adult_test": "测试集", "total": "合计"}
    for key in ("adult_data", "adult_test", "total"):
        value = report.get(key) if isinstance(report, dict) else None
        check(key, value == EXPECTED[key],
              f"{labels[key]}按 audit.py 口径的高收入记录数为 {EXPECTED[key]}")

    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]), Path(__file__).resolve().parents[1] / "inputs")
    except Exception as error:  # noqa: BLE001 - 评分器故障须区别于有效拒绝
        print(f"评分器故障：{error}", file=sys.stderr)
        sys.exit(2)
    passed = bool(checks) and all(check["passed"] for check in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
