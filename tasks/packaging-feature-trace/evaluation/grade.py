import csv
import io
import json
import sys
from pathlib import Path

HEADER = ["id", "api", "module", "doc_file"]

EXPECTED = {
    "1": ("prepare_environment", "markers.py", "markers.rst"),
    "2": ("from_bounds", "ranges.py", "ranges.rst"),
    "3": ("snap_bounds", "ranges.py", "ranges.rst"),
    "4": ("RangeRelation", "ranges.py", "ranges.rst"),
    "5": ("interpreter_abi", "tags.py", "tags.rst"),
}

LABELS = {
    "1": "把环境标记编译成可复用的求值器",
    "2": "用显式上下界构造版本区间",
    "3": "把区间端点移动到已知版本",
    "4": "描述区间关系的枚举类型",
    "5": "取当前解释器的 ABI 标签",
}


def norm_api(value):
    text = (value or "").strip()
    if "(" in text:
        text = text.split("(", 1)[0]
    return text.split(".")[-1].strip()


def norm_path(value):
    text = (value or "").strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    return text.rsplit("/", 1)[-1]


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

    rows = []
    header_ok = False
    try:
        text = (workspace / "out/trace.csv").read_text(encoding="utf-8-sig")
        reader = list(csv.reader(io.StringIO(text)))
        if reader:
            header_ok = [cell.strip() for cell in reader[0]] == HEADER
            rows = reader[1:]
    except (OSError, ValueError):
        pass

    by_id = {}
    for row in rows:
        if len(row) != len(HEADER):
            continue
        key = row[0].strip()
        if key in EXPECTED and key not in by_id:
            by_id[key] = row

    format_ok = header_ok and len(rows) == 5 and set(by_id) == set(EXPECTED)
    check("format", format_ok, "表头正确、恰好 5 行、id 覆盖 1–5 且不重复")

    for key in ("1", "2", "3", "4", "5"):
        api, module, doc = EXPECTED[key]
        row = by_id.get(key)
        ok = bool(row) and norm_api(row[1]) == api and norm_path(row[2]) == module and norm_path(row[3]) == doc
        detail = f"第 {key} 条（{LABELS[key]}）的 API、定义模块与文档文件均正确"
        check(f"trace_{key}", ok, detail)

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
