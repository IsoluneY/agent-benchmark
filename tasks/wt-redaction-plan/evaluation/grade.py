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
    try: actual=load(workspace/"out/redaction-plan.json")
    except (OSError,ValueError): actual=None
    valid=isinstance(actual,dict) and set(actual)=={"documents"}
    rows=rows_by_id(actual["documents"],"document",["document","redact_fields"]) if valid else None
    shape=rows is not None and set(rows)=={"D1","D2"} and all(string_set(r["redact_fields"]) is not None for r in rows.values())
    sets={k:string_set(v["redact_fields"]) for k,v in rows.items()} if shape else {}
    check("document_coverage",shape,"每份文档恰好一个清单，字段ID不重复，文档和字段数组次序不限")
    check("mandatory_redaction",shape and "f2" in sets["D1"] and "g1" in sets["D2"],"强制遮盖个人邮箱与薪资，身份或同意不能覆盖")
    check("consent_validity",shape and {"f3","f4"}<=sets["D1"] and "g3" in sets["D2"],"到期同意和用途不匹配的同意不允许公开")
    check("minimal_redaction",shape and sets["D1"]=={"f2","f3","f4"} and sets["D2"]=={"g1","g3"},"仅遮盖必要字段，不额外遮盖staff默认公开或有效同意字段")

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
