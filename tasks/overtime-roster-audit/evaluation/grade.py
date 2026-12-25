import csv
import json
import re
import sys
from pathlib import Path

TASK_ROOT = Path(__file__).resolve().parents[1]
CHECK_IDS = [
    "inputs_preserved",
    "fact_corrections",
    "payroll_minutes",
    "payroll_pay",
    "night_allowance",
    "exceptions",
    "summary_totals",
    "cross_artifact_consistency",
]
OUT_FILES = {"payroll.csv", "exceptions.csv", "summary.json", "corrections.csv"}
PAY_COLS = [
    "employee_id", "regular_min", "ot15_min", "ot20_min", "ot30_min",
    "comp_used_min", "ot15_bill_min", "pay_cents", "night_allowance_cents",
]
MIN_COLS = ("regular_min", "ot15_min", "ot20_min", "ot30_min", "comp_used_min", "ot15_bill_min")
SUM_KEYS = {
    "employee_count", "exception_count", "total_regular_min", "total_ot15_min",
    "total_ot20_min", "total_ot30_min", "total_comp_used_min", "total_pay_cents",
    "total_night_allowance_cents",
}
INT_RE = re.compile(r"^\d+$")


def strict_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k] = v
    return result


def to_int(value):
    if not isinstance(value, str) or not INT_RE.fullmatch(value):
        raise ValueError(f"invalid non-negative integer: {value!r}")
    return int(value)


def read_table(path, columns):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, strict=True))
    if not rows:
        raise ValueError("empty CSV")
    header = rows[0]
    if len(header) != len(set(header)) or set(header) != set(columns):
        raise ValueError(f"unexpected header: {header}")
    result = []
    for r in rows[1:]:
        if len(r) != len(header):
            raise ValueError("row length mismatch")
        result.append(dict(zip(header, r)))
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def file_map(directory):
    if not directory.is_dir():
        raise ValueError("missing directory")
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file()
    }


def load_payroll(workspace):
    rows = read_table(workspace / "out" / "payroll.csv", PAY_COLS)
    typed = []
    for r in rows:
        t = {"employee_id": r["employee_id"]}
        for c in PAY_COLS[1:]:
            t[c] = to_int(r[c])
        typed.append(t)
    ids = [r["employee_id"] for r in typed]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate employee_id in payroll.csv")
    return sorted(typed, key=lambda r: r["employee_id"])


def load_exceptions(workspace):
    rows = read_table(workspace / "out" / "exceptions.csv", ["employee_id", "shift_id", "reason"])
    keys = [(r["employee_id"], r["shift_id"]) for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate (employee_id, shift_id) in exceptions.csv")
    return sorted(rows, key=lambda r: (r["employee_id"], r["shift_id"]))


def grade(workspace):
    workspace = Path(workspace)
    expected = json.loads((TASK_ROOT / "evaluation" / "expected.json").read_text(encoding="utf-8"))
    checks = []

    def run(cid, fn):
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"exception: {type(exc).__name__}: {exc}"
        checks.append({"id": cid, "passed": bool(ok), "detail": str(detail)})

    def c_inputs():
        same = file_map(workspace / "inputs") == file_map(TASK_ROOT / "inputs")
        return same, "inputs file set and bytes match" if same else "inputs missing or modified"

    def c_corr():
        rows = read_table(workspace / "out" / "corrections.csv", ["ref_id", "corrected_value"])
        got = {}
        for r in rows:
            if r["ref_id"] in got:
                return False, "duplicate ref_id"
            got[r["ref_id"]] = r["corrected_value"]
        ok = len(rows) == 3 and strict_equal(got, expected["corrections"])
        return ok, "corrections match" if ok else f"corrections mismatch: {got}"

    def c_minutes():
        got = [{k: r[k] for k in ("employee_id", *MIN_COLS)} for r in load_payroll(workspace)]
        exp = sorted(({k: r[k] for k in ("employee_id", *MIN_COLS)} for r in expected["payroll"]), key=lambda r: r["employee_id"])
        ok = strict_equal(got, exp)
        return ok, "payroll minute fields match" if ok else "payroll minute fields mismatch"

    def c_pay():
        got = [{"employee_id": r["employee_id"], "pay_cents": r["pay_cents"]} for r in load_payroll(workspace)]
        exp = sorted(({"employee_id": r["employee_id"], "pay_cents": r["pay_cents"]} for r in expected["payroll"]), key=lambda r: r["employee_id"])
        ok = strict_equal(got, exp)
        return ok, "pay_cents match" if ok else "pay_cents mismatch"

    def c_night():
        got = [{"employee_id": r["employee_id"], "night_allowance_cents": r["night_allowance_cents"]} for r in load_payroll(workspace)]
        exp = sorted(({"employee_id": r["employee_id"], "night_allowance_cents": r["night_allowance_cents"]} for r in expected["payroll"]), key=lambda r: r["employee_id"])
        s = read_json(workspace / "out" / "summary.json")
        sum_ok = isinstance(s, dict) and strict_equal(s.get("total_night_allowance_cents"), expected["summary"]["total_night_allowance_cents"])
        ok = strict_equal(got, exp) and sum_ok
        return ok, "night allowance matches" if ok else "night_allowance_cents or total_night_allowance_cents mismatch"

    def c_exc():
        got = load_exceptions(workspace)
        exp = sorted(expected["exceptions"], key=lambda r: (r["employee_id"], r["shift_id"]))
        s = read_json(workspace / "out" / "summary.json")
        sum_ok = isinstance(s, dict) and strict_equal(s.get("exception_count"), expected["summary"]["exception_count"])
        ok = strict_equal(got, exp) and sum_ok
        return ok, "exceptions match" if ok else "exceptions.csv or exception_count mismatch"

    def c_sum():
        s = read_json(workspace / "out" / "summary.json")
        if not isinstance(s, dict) or set(s.keys()) != SUM_KEYS:
            return False, f"summary keys mismatch: {list(s.keys()) if isinstance(s, dict) else type(s)}"
        es = expected["summary"]
        got = {k: v for k, v in s.items() if k != "total_night_allowance_cents"}
        exp = {k: v for k, v in es.items() if k != "total_night_allowance_cents"}
        ok = strict_equal(got, exp)
        return ok, "non-night summary totals match" if ok else "summary totals mismatch"

    def c_cross():
        out = workspace / "out"
        actual_files = {p.name for p in out.iterdir() if p.is_file()} if out.is_dir() else set()
        if actual_files != OUT_FILES:
            return False, f"unexpected out file set: {sorted(actual_files)}"
        pay = load_payroll(workspace)
        exc = load_exceptions(workspace)
        s = read_json(workspace / "out" / "summary.json")
        if not isinstance(s, dict) or set(s.keys()) != SUM_KEYS:
            return False, "summary.json key set invalid"
        with (TASK_ROOT / "inputs" / "employees.csv").open(encoding="utf-8-sig", newline="") as f:
            emps = {r["employee_id"]: r for r in csv.DictReader(f)}
        if {r["employee_id"] for r in pay} != set(emps):
            return False, "payroll employee set differs from employees.csv"
        if s["employee_count"] != len(pay) or type(s["employee_count"]) is not int:
            return False, "employee_count inconsistent"
        if s["exception_count"] != len(exc) or type(s["exception_count"]) is not int:
            return False, "exception_count inconsistent"
        for r in exc:
            if r["reason"] != "missing_punch" or r["employee_id"] not in emps:
                return False, "invalid exception row"
        for col, key in [
            ("regular_min", "total_regular_min"), ("ot15_min", "total_ot15_min"),
            ("ot20_min", "total_ot20_min"), ("ot30_min", "total_ot30_min"),
            ("comp_used_min", "total_comp_used_min"), ("pay_cents", "total_pay_cents"),
            ("night_allowance_cents", "total_night_allowance_cents"),
        ]:
            if type(s[key]) is not int or s[key] != sum(r[col] for r in pay):
                return False, f"{key} does not equal sum of payroll.csv {col}"
        for r in pay:
            if r["ot15_bill_min"] != r["ot15_min"] - r["comp_used_min"]:
                return False, f"ot15_bill_min mismatch for {r['employee_id']}"
            m = int(emps[r["employee_id"]]["hourly_rate_cents"]) // 60
            expect_pay = r["regular_min"] * m + r["ot15_bill_min"] * (3 * m // 2) + r["ot20_min"] * (2 * m) + r["ot30_min"] * (3 * m)
            if r["pay_cents"] != expect_pay:
                return False, f"pay_cents formula mismatch for {r['employee_id']}"
        return True, "all internal totals and pay formulas consistent"

    for cid, fn in [
        ("inputs_preserved", c_inputs),
        ("fact_corrections", c_corr),
        ("payroll_minutes", c_minutes),
        ("payroll_pay", c_pay),
        ("night_allowance", c_night),
        ("exceptions", c_exc),
        ("summary_totals", c_sum),
        ("cross_artifact_consistency", c_cross),
    ]:
        run(cid, fn)
    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]))
    except Exception as exc:
        checks = [{"id": cid, "passed": False, "detail": f"grader error: {exc}"} for cid in CHECK_IDS]
    passed = bool(checks) and all(c["passed"] for c in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
