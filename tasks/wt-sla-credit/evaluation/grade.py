import csv
import json
import re
import sys
from pathlib import Path


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def input_files(directory):
    if not directory.is_dir() or directory.is_symlink() or directory.is_junction():
        return None
    files = {}
    for file in directory.rglob("*"):
        if file.is_symlink() or file.is_junction():
            return None
        if file.is_file():
            files[file.relative_to(directory).as_posix()] = file.read_bytes()
    return files


def equal(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return set(left) == set(right) and all(equal(value, right[key]) for key, value in left.items())
    if isinstance(left, list):
        return len(left) == len(right) and all(equal(a, b) for a, b in zip(left, right))
    return left == right


def rows_by_id(rows, key, fields):
    if not isinstance(rows,list) or not all(isinstance(r,dict) and set(r)==set(fields) and isinstance(r.get(key),str) for r in rows):
        return None
    result={r[key]:r for r in rows}
    return result if len(result)==len(rows) else None


def string_set(value):
    if not isinstance(value,list) or not all(type(x) is str for x in value) or len(set(value))!=len(value):
        return None
    return set(value)


def grade(workspace):
    original = Path(__file__).resolve().parents[1] / "inputs"
    expected = load(Path(__file__).with_name("expected.json"))
    checks=[]
    def check(id, passed, detail):
        checks.append(dict(id=id,passed=bool(passed),detail=detail))
    check("inputs_preserved", input_files(workspace/"inputs")==input_files(original), "原始输入文件集合与字节保持一致")
    try: actual=load(workspace/"out/sla-audit.json")
    except (OSError,ValueError): actual=None
    shape=isinstance(actual,dict) and set(actual)=={"downtime_minutes","credit_cents","counted_incidents"}
    check("artifact_schema",shape,"交付单个SLA审计对象及三个约定字段")
    check("covered_minutes",shape and equal(expected["downtime_minutes"],actual["downtime_minutes"]),"半开区间取窗、合并重叠并扣除已批准维护，计40分钟")
    check("credit",shape and equal(expected["credit_cents"],actual["credit_cents"]),"扣除免费10分钟后赔600分，不重复扣免赔额")
    check("incident_scope",shape and string_set(actual["counted_incidents"])==set(expected["counted_incidents"]),"仅包含扣除维护后仍有分钟的O1/O2/O4，集合次序不限")

    return checks


if __name__ == "__main__":
    try:
        checks=grade(Path(sys.argv[1]))
        passed=bool(checks) and all(c["passed"] for c in checks)
        print(json.dumps(dict(passed=passed,checks=checks),ensure_ascii=True))
        sys.exit(0 if passed else 1)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("评分工程故障: "+str(error),file=sys.stderr)
        sys.exit(2)
