import json
import sys
from pathlib import Path

EXPECTED = {
    "pr": 1473,
    "files": {
        "docs/ranges.rst",
        "src/packaging/ranges.py",
        "tests/property/test_ranges_set_relations.py",
        "tests/test_ranges.py",
    },
}
TITLE_MARKERS = ("VersionRange.relation", "RangeRelation")


def norm_path(value):
    text = str(value or "").strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    return text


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
    check("inputs_preserved", preserved, "inputs/ 未被修改")

    report = None
    try:
        report = json.loads((workspace / "out/pr.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        report = None

    check("format",
          isinstance(report, dict) and set(report) == {"pr", "title", "files"}
          and type(report.get("pr")) is int and isinstance(report.get("title"), str)
          and isinstance(report.get("files"), list)
          and all(isinstance(item, str) for item in report.get("files", [])),
          "out/pr.json 只含 pr、title、files 三个键且类型正确")

    check("pr_number", isinstance(report, dict) and report.get("pr") == EXPECTED["pr"],
          "PR 编号正确（1473）")

    title = report.get("title", "") if isinstance(report, dict) else ""
    check("title_accurate",
          all(marker in title for marker in TITLE_MARKERS),
          "标题包含 VersionRange.relation 与 RangeRelation")

    files = {norm_path(item) for item in report.get("files", [])} if isinstance(report, dict) else set()
    check("files_complete", files == EXPECTED["files"],
          "改动文件集合完整（含 tests/property/ 下的测试文件）")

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
