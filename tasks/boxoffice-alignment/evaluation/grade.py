import json
import sys
from pathlib import Path

EXPECTED = 10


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
        report = json.loads((workspace / "out/answer.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        report = None

    pairs = report.get("pairs") if isinstance(report, dict) else None
    structure = (
        isinstance(report, dict)
        and set(report) == {"count", "pairs"}
        and type(report.get("count")) is int
        and isinstance(pairs, list)
        and all(isinstance(item, list) and len(item) == 2
                and all(isinstance(name, str) for name in item) for item in pairs)
    )
    check("format", structure, "out/answer.json 只含 count 与 pairs，pairs 每项为两个片名")

    count = report.get("count") if isinstance(report, dict) else None
    check("count", count == EXPECTED,
          f"两榜前 10 的同一电影数量为 {EXPECTED}")

    consistent = isinstance(pairs, list) and isinstance(count, int) and len(pairs) == count
    check("pairs_consistent", consistent, "pairs 条数与 count 一致")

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
