import csv
import json
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

TASK_ROOT = Path(__file__).resolve().parents[1]
CHECK_IDS = [
    "inputs_preserved", "fact_corrections", "payroll_minutes", "payroll_pay", "night_allowance",
    "backfill_feasibility", "backfill_optimal_cost", "summary_totals", "cross_artifact_consistency",
]
OUT_FILES = {"payroll.csv", "exceptions.csv", "backfill_plan.csv", "summary.json", "corrections.csv"}
PAY_COLS = ["employee_id", "regular_min", "ot15_min", "ot20_min", "ot30_min", "comp_used_min", "ot15_bill_min", "pay_cents", "night_allowance_cents"]
MIN_COLS = ("regular_min", "ot15_min", "ot20_min", "ot30_min", "comp_used_min", "ot15_bill_min")
SUM_KEYS = {
    "employee_count", "exception_count", "total_regular_min", "total_ot15_min", "total_ot20_min",
    "total_ot30_min", "total_comp_used_min", "total_pay_cents", "total_night_allowance_cents",
    "backfill_total_cost_cents", "backfill_gap_count",
}
BASE_SUM_KEYS = SUM_KEYS - {"backfill_total_cost_cents", "backfill_gap_count"}
INT_RE = re.compile(r"^\d+$")
TS_FMT = "%Y-%m-%d %H:%M"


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


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def to_int(value):
    if type(value) is not str or not INT_RE.fullmatch(value):
        raise ValueError(f"invalid non-negative integer: {value!r}")
    return int(value)


def read_table(path, columns):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        raw = list(csv.reader(f, strict=True))
    if not raw:
        raise ValueError("empty CSV")
    header = raw[0]
    if len(header) != len(set(header)) or set(header) != set(columns):
        raise ValueError(f"unexpected header: {header}")
    result = []
    for row in raw[1:]:
        if len(row) != len(header):
            raise ValueError("row length mismatch")
        result.append(dict(zip(header, row)))
    return result


def file_map(directory):
    if not directory.is_dir():
        raise ValueError("missing directory")
    return {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def load_payroll(workspace):
    rows = read_table(workspace / "out" / "payroll.csv", PAY_COLS)
    typed = []
    for r in rows:
        item = {"employee_id": r["employee_id"]}
        for c in PAY_COLS[1:]:
            item[c] = to_int(r[c])
        typed.append(item)
    if len({r["employee_id"] for r in typed}) != len(typed):
        raise ValueError("duplicate employee_id")
    return sorted(typed, key=lambda r: r["employee_id"])


def load_exceptions(workspace):
    rows = read_table(workspace / "out" / "exceptions.csv", ["employee_id", "shift_id", "reason"])
    keys = [(r["employee_id"], r["shift_id"]) for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate exception key")
    return sorted(rows, key=lambda r: (r["employee_id"], r["shift_id"]))


def parse_local(value):
    return datetime.strptime(value, TS_FMT)


def load_plan(workspace):
    rows = read_table(workspace / "out" / "backfill_plan.csv", ["gap_id", "employee_id", "cost_cents"])
    if len({r["gap_id"] for r in rows}) != len(rows):
        raise ValueError("duplicate gap_id")
    return rows


def backfill_inputs():
    inputs = TASK_ROOT / "inputs"
    with (inputs / "gaps.csv").open(encoding="utf-8-sig", newline="") as f:
        gaps = sorted(list(csv.DictReader(f)), key=lambda r: r["gap_id"])
    with (inputs / "candidates.csv").open(encoding="utf-8-sig", newline="") as f:
        candidates = {r["employee_id"]: r for r in csv.DictReader(f)}
    with (inputs / "availability.csv").open(encoding="utf-8-sig", newline="") as f:
        availability = list(csv.DictReader(f))
    with (inputs / "shifts.csv").open(encoding="utf-8-sig", newline="") as f:
        shifts = list(csv.DictReader(f))
    avail = defaultdict(list)
    for a in availability:
        avail[a["employee_id"]].append((parse_local(a["avail_start"]), parse_local(a["avail_end"])))
    existing = defaultdict(list)
    existing_minutes = defaultdict(int)
    for s in shifts:
        existing[s["employee_id"]].append((parse_local(s["sched_start"]), parse_local(s["sched_end"])))
        existing_minutes[s["employee_id"]] += int(s["planned_min"])
    return gaps, candidates, avail, existing, existing_minutes


def static_eligible(gap, candidate, avail):
    if gap["need_skill"] not in candidate["skills"].split(";"):
        return False
    start, end = parse_local(gap["start"]), parse_local(gap["end"])
    return any(a <= start and end <= b for a, b in avail[candidate["employee_id"]])


def rest_valid(intervals):
    ordered = sorted(intervals)
    for i in range(1, len(ordered)):
        if int((ordered[i][0] - ordered[i - 1][1]).total_seconds() // 60) < 660:
            return False
    return True


def independent_optimum(gaps, candidates, avail, existing, existing_minutes):
    """Independent exhaustive branch-and-bound (no memoized reference DFS)."""
    options = []
    for gap in gaps:
        current = []
        for eid, c in sorted(candidates.items()):
            if static_eligible(gap, c, avail):
                current.append((eid, int(gap["gap_minutes"]) * (int(c["hourly_rate_cents"]) // 60)))
        options.append(sorted(current, key=lambda x: (x[1], x[0])))
    suffix = [0] * (len(gaps) + 1)
    for i in range(len(gaps) - 1, -1, -1):
        if not options[i]:
            raise ValueError("gap has no static candidate")
        suffix[i] = suffix[i + 1] + options[i][0][1]
    best = [10**30]
    selected = defaultdict(list)
    used_minutes = defaultdict(int)

    def search(pos, cost):
        if cost + suffix[pos] >= best[0]:
            return
        if pos == len(gaps):
            best[0] = cost
            return
        gap = gaps[pos]
        start, end = parse_local(gap["start"]), parse_local(gap["end"])
        minutes = int(gap["gap_minutes"])
        for eid, edge_cost in options[pos]:
            cap = int(candidates[eid]["weekly_cap_min"])
            if existing_minutes[eid] + used_minutes[eid] + minutes > cap:
                continue
            intervals = existing[eid] + selected[eid] + [(start, end)]
            if not rest_valid(intervals):
                continue
            selected[eid].append((start, end))
            used_minutes[eid] += minutes
            search(pos + 1, cost + edge_cost)
            used_minutes[eid] -= minutes
            selected[eid].pop()

    search(0, 0)
    if best[0] == 10**30:
        raise ValueError("no feasible full cover")
    return best[0]


def validate_plan(rows, gaps, candidates, avail, existing, existing_minutes):
    gap_map = {g["gap_id"]: g for g in gaps}
    if len(rows) != len(gaps) or {r["gap_id"] for r in rows} != set(gap_map):
        return False, "backfill_plan must cover every gap exactly once"
    assigned = defaultdict(list)
    used_minutes = defaultdict(int)
    for r in rows:
        eid = r["employee_id"]
        if eid not in candidates:
            return False, f"unknown candidate {eid}"
        gap = gap_map[r["gap_id"]]
        if not static_eligible(gap, candidates[eid], avail):
            return False, f"skill/availability mismatch at {r['gap_id']}/{eid}"
        minutes = int(gap["gap_minutes"])
        expected_cost = minutes * (int(candidates[eid]["hourly_rate_cents"]) // 60)
        if to_int(r["cost_cents"]) != expected_cost:
            return False, f"cost mismatch at {r['gap_id']}"
        used_minutes[eid] += minutes
        assigned[eid].append((parse_local(gap["start"]), parse_local(gap["end"])))
    for eid in candidates:
        if existing_minutes[eid] + used_minutes[eid] > int(candidates[eid]["weekly_cap_min"]):
            return False, f"weekly cap exceeded for {eid}"
        if not rest_valid(existing[eid] + assigned[eid]):
            return False, f"11-hour rest interval violated for {eid}"
    return True, "all backfill hard constraints and row costs valid"


def grade(workspace):
    workspace = Path(workspace)
    expected = read_json(TASK_ROOT / "evaluation" / "expected.json")
    checks = []

    def run(cid, fn):
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        checks.append({"id": cid, "passed": bool(ok), "detail": str(detail)})

    def c_inputs():
        same = file_map(workspace / "inputs") == file_map(TASK_ROOT / "inputs")
        return same, "inputs preserved" if same else "inputs missing or modified"

    def c_corr():
        rows = read_table(workspace / "out" / "corrections.csv", ["ref_id", "corrected_value"])
        if len(rows) != 3 or len({r["ref_id"] for r in rows}) != 3:
            return False, "corrections must have three unique rows"
        got = {r["ref_id"]: r["corrected_value"] for r in rows}
        ok = strict_equal(got, expected["corrections"])
        return ok, "corrections match" if ok else f"corrections mismatch: {got}"

    def c_minutes():
        got = [{k: r[k] for k in ("employee_id", *MIN_COLS)} for r in load_payroll(workspace)]
        exp = sorted(({k: r[k] for k in ("employee_id", *MIN_COLS)} for r in expected["payroll"]), key=lambda r: r["employee_id"])
        exceptions_ok = load_exceptions(workspace) == sorted(expected["exceptions"], key=lambda r: (r["employee_id"], r["shift_id"]))
        ok = strict_equal(got, exp) and exceptions_ok
        return ok, "payroll minutes and missing-punch exceptions match" if ok else "payroll minutes or exceptions mismatch"

    def c_pay():
        got = [{"employee_id": r["employee_id"], "pay_cents": r["pay_cents"]} for r in load_payroll(workspace)]
        exp = sorted(({"employee_id": r["employee_id"], "pay_cents": r["pay_cents"]} for r in expected["payroll"]), key=lambda r: r["employee_id"])
        ok = strict_equal(got, exp)
        return ok, "pay_cents match" if ok else "pay_cents mismatch"

    def c_night():
        got = [{"employee_id": r["employee_id"], "night_allowance_cents": r["night_allowance_cents"]} for r in load_payroll(workspace)]
        exp = sorted(({"employee_id": r["employee_id"], "night_allowance_cents": r["night_allowance_cents"]} for r in expected["payroll"]), key=lambda r: r["employee_id"])
        summary = read_json(workspace / "out" / "summary.json")
        ok = strict_equal(got, exp) and type(summary.get("total_night_allowance_cents")) is int and summary["total_night_allowance_cents"] == expected["summary"]["total_night_allowance_cents"]
        return ok, "night allowances match" if ok else "night allowance detail or total mismatch"

    def c_backfill_feasible():
        data = backfill_inputs()
        ok, detail = validate_plan(load_plan(workspace), *data)
        return ok, detail

    def c_backfill_optimal():
        data = backfill_inputs()
        gaps, candidates, _, _, _ = data
        rows = load_plan(workspace)
        ok, detail = validate_plan(rows, *data)
        if not ok:
            return False, detail
        value = sum(to_int(r["cost_cents"]) for r in rows)
        optimum = independent_optimum(*data)
        summary = read_json(workspace / "out" / "summary.json")
        summary_ok = type(summary.get("backfill_total_cost_cents")) is int and summary["backfill_total_cost_cents"] == value
        passed = value == optimum and summary_ok
        return passed, f"candidate and summary equal independent minimum {optimum}" if passed else f"candidate/summary {value}/{summary.get('backfill_total_cost_cents')} != minimum {optimum}"

    def c_summary():
        summary = read_json(workspace / "out" / "summary.json")
        if type(summary) is not dict or set(summary) != SUM_KEYS or any(type(summary[k]) is not int for k in SUM_KEYS):
            return False, "summary keys or strict integer types invalid"
        got = {k: summary[k] for k in BASE_SUM_KEYS}
        exp = {k: expected["summary"][k] for k in BASE_SUM_KEYS}
        ok = strict_equal(got, exp)
        return ok, "payroll summary totals match" if ok else "payroll summary totals mismatch"

    def c_cross():
        out = workspace / "out"
        files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} if out.is_dir() else set()
        if files != OUT_FILES:
            return False, f"out file set mismatch: {sorted(files)}"
        payroll = load_payroll(workspace)
        exceptions = load_exceptions(workspace)
        plan = load_plan(workspace)
        summary = read_json(workspace / "out" / "summary.json")
        if type(summary) is not dict or set(summary) != SUM_KEYS or any(type(summary[k]) is not int for k in SUM_KEYS):
            return False, "summary schema invalid"
        with (TASK_ROOT / "inputs" / "employees.csv").open(encoding="utf-8-sig", newline="") as f:
            employees = {r["employee_id"]: r for r in csv.DictReader(f)}
        if {r["employee_id"] for r in payroll} != set(employees) or summary["employee_count"] != len(payroll):
            return False, "employee coverage/count mismatch"
        if summary["exception_count"] != len(exceptions) or any(r["reason"] != "missing_punch" for r in exceptions):
            return False, "exception count/reason mismatch"
        for col, key in [
            ("regular_min", "total_regular_min"), ("ot15_min", "total_ot15_min"),
            ("ot20_min", "total_ot20_min"), ("ot30_min", "total_ot30_min"),
            ("comp_used_min", "total_comp_used_min"), ("pay_cents", "total_pay_cents"),
            ("night_allowance_cents", "total_night_allowance_cents"),
        ]:
            if summary[key] != sum(r[col] for r in payroll):
                return False, f"{key} inconsistent with payroll"
        for r in payroll:
            if r["ot15_bill_min"] != r["ot15_min"] - r["comp_used_min"]:
                return False, f"ot15 bill mismatch for {r['employee_id']}"
            m = int(employees[r["employee_id"]]["hourly_rate_cents"]) // 60
            pay = r["regular_min"] * m + r["ot15_bill_min"] * (3 * m // 2) + r["ot20_min"] * 2 * m + r["ot30_min"] * 3 * m
            if r["pay_cents"] != pay:
                return False, f"pay formula mismatch for {r['employee_id']}"
        if summary["backfill_gap_count"] != len(plan) or summary["backfill_total_cost_cents"] != sum(to_int(r["cost_cents"]) for r in plan):
            return False, "backfill summary inconsistent with plan"
        return True, "all artifacts internally consistent; payroll and backfill costs remain separate"

    for cid, fn in [
        ("inputs_preserved", c_inputs), ("fact_corrections", c_corr),
        ("payroll_minutes", c_minutes), ("payroll_pay", c_pay), ("night_allowance", c_night),
        ("backfill_feasibility", c_backfill_feasible), ("backfill_optimal_cost", c_backfill_optimal),
        ("summary_totals", c_summary), ("cross_artifact_consistency", c_cross),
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
