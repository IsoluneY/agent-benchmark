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
    rows=[]; summary=None
    try:
        with (workspace/"out/reimbursement.csv").open(encoding="utf-8-sig",newline="") as file:
            reader=csv.DictReader(file,strict=True)
            if reader.fieldnames != ["claim","pay_cents","status"]: raise ValueError("header")
            for row in reader:
                if set(row)!={"claim","pay_cents","status"} or row["pay_cents"] is None or not re.fullmatch(r"0|[1-9][0-9]*",row["pay_cents"]): raise ValueError("row")
                rows.append(dict(claim=row["claim"],pay_cents=int(row["pay_cents"]),status=row["status"]))
        summary=load(workspace/"out/summary.json")
    except (OSError,ValueError,csv.Error):
        rows=[]
    actual=rows_by_id(rows,"claim",["claim","pay_cents","status"])
    wanted={r["claim"]:r for r in expected["claims"]}
    coverage=actual is not None and set(actual)==set(wanted)
    check("claim_coverage",coverage,"每笔申请恰好出现一次，CSV字段和整数金额合法；行序不限")
    check("eligibility",coverage and all(actual[k]["status"]==v["status"] for k,v in wanted.items()),"按去重、审批和费用类别优先级判断状态")
    check("daily_limits",coverage and all(equal(actual[k]["pay_cents"],v["pay_cents"]) for k,v in wanted.items()),"汇率四舍五入后逐人逐日逐类应用累计上限")
    counts={s:sum(r["status"]==s for r in expected["claims"]) for s in ["paid","duplicate","unapproved","excluded"]}
    wanted_summary=dict(total_cents=expected["total_cents"],counts=counts)
    consistent=coverage and sum(r["pay_cents"] for r in rows)==expected["total_cents"]
    check("summary",equal(wanted_summary,summary) and consistent,"汇总总额16700分、状态数量及CSV合计一致")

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
