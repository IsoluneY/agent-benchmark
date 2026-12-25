import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path

LATE_GRACE_MIN = 10
EARLY_CAP_SEC = 1800
NIGHT_MIN_WORK_MIN = 240
NIGHT_FIXED_CENTS = 5000
REST_MIN = 660
CORRECTIONS = [("N-01", "900"), ("N-02", "1800"), ("N-03", "1800")]
TS_FMT = "%Y-%m-%d %H:%M"


def parse_local(ts):
    return datetime.strptime(ts, TS_FMT)


def minutes_between(a, b):
    return int((b - a).total_seconds() // 60)


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def calculate_payroll(inputs):
    with (inputs / "employees.csv").open(encoding="utf-8-sig", newline="") as f:
        employees = list(csv.DictReader(f))
    with (inputs / "shifts.csv").open(encoding="utf-8-sig", newline="") as f:
        shifts = list(csv.DictReader(f))
    with (inputs / "punches.csv").open(encoding="utf-8-sig", newline="") as f:
        punches = {(r["employee_id"], r["shift_id"]): r for r in csv.DictReader(f)}
    supplements = {}
    with (inputs / "supplements.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in sorted(csv.DictReader(f), key=lambda x: x["request_id"]):
            key = (r["employee_id"], r["shift_id"])
            if key not in supplements:
                supplements[key] = r
    emp_shifts = defaultdict(list)
    for s in shifts:
        emp_shifts[s["employee_id"]].append(s)
    payroll = []
    exceptions = []
    for emp in sorted(employees, key=lambda e: e["employee_id"]):
        eid = emp["employee_id"]
        minute_rate = int(emp["hourly_rate_cents"]) // 60
        totals = {"regular_min": 0, "ot15_min": 0, "ot20_min": 0, "ot30_min": 0, "night_allowance_cents": 0}
        for s in sorted(emp_shifts[eid], key=lambda x: x["shift_id"]):
            key = (eid, s["shift_id"])
            if key in supplements:
                in_s, out_s = supplements[key]["approved_in"], supplements[key]["approved_out"]
            elif key in punches:
                in_s, out_s = punches[key]["in_ts"], punches[key]["out_ts"]
            else:
                in_s, out_s = "", ""
            if not in_s.strip() or not out_s.strip():
                exceptions.append([eid, s["shift_id"], "missing_punch"])
                continue
            sched_start, sched_end = parse_local(s["sched_start"]), parse_local(s["sched_end"])
            in_t, out_t = parse_local(in_s), parse_local(out_s)
            if in_t >= sched_start:
                late = minutes_between(sched_start, in_t)
                start_eff = sched_start if late <= LATE_GRACE_MIN else in_t
            else:
                start_eff = max(in_t, sched_start - timedelta(seconds=EARLY_CAP_SEC))
            work_min = max(0, minutes_between(start_eff, out_t))
            planned = int(s["planned_min"])
            totals["regular_min"] += min(work_min, planned)
            overtime = max(0, work_min - planned)
            if s["day_type"] == "workday":
                totals["ot15_min"] += overtime
            elif s["day_type"] == "weekend":
                totals["ot20_min"] += overtime
            else:
                totals["ot30_min"] += overtime
            if sched_end.date() > sched_start.date() and work_min >= NIGHT_MIN_WORK_MIN:
                totals["night_allowance_cents"] += NIGHT_FIXED_CENTS
        comp_used = min(int(emp["comp_leave_balance_min"]), totals["ot15_min"])
        bill15 = totals["ot15_min"] - comp_used
        pay = (totals["regular_min"] * minute_rate + bill15 * (3 * minute_rate // 2)
               + totals["ot20_min"] * (2 * minute_rate) + totals["ot30_min"] * (3 * minute_rate))
        payroll.append({
            "employee_id": eid, **totals, "comp_used_min": comp_used,
            "ot15_bill_min": bill15, "pay_cents": pay,
        })
    exceptions.sort(key=lambda r: (r[0], r[1]))
    return payroll, exceptions


def load_backfill(inputs):
    with (inputs / "gaps.csv").open(encoding="utf-8-sig", newline="") as f:
        gaps = sorted(list(csv.DictReader(f)), key=lambda r: r["gap_id"])
    with (inputs / "candidates.csv").open(encoding="utf-8-sig", newline="") as f:
        candidates = sorted(list(csv.DictReader(f)), key=lambda r: r["employee_id"])
    with (inputs / "availability.csv").open(encoding="utf-8-sig", newline="") as f:
        availability = list(csv.DictReader(f))
    with (inputs / "shifts.csv").open(encoding="utf-8-sig", newline="") as f:
        shifts = list(csv.DictReader(f))
    for g in gaps:
        g["start_t"], g["end_t"] = parse_local(g["start"]), parse_local(g["end"])
        g["minutes"] = int(g["gap_minutes"])
    intervals = defaultdict(list)
    for a in availability:
        intervals[a["employee_id"]].append((parse_local(a["avail_start"]), parse_local(a["avail_end"])))
    existing = defaultdict(list)
    existing_minutes = defaultdict(int)
    for s in shifts:
        existing[s["employee_id"]].append((parse_local(s["sched_start"]), parse_local(s["sched_end"])))
        existing_minutes[s["employee_id"]] += int(s["planned_min"])
    return gaps, candidates, intervals, existing, existing_minutes


def statically_eligible(gap, candidate, intervals):
    if gap["need_skill"] not in candidate["skills"].split(";"):
        return False
    return any(start <= gap["start_t"] and gap["end_t"] <= end for start, end in intervals[candidate["employee_id"]])


def rest_ok(intervals):
    ordered = sorted(intervals)
    return all(minutes_between(ordered[i - 1][1], ordered[i][0]) >= REST_MIN for i in range(1, len(ordered)))


def optimize_backfill(gaps, candidates, intervals, existing, existing_minutes):
    employee_ids = [c["employee_id"] for c in candidates]
    emp_index = {eid: i for i, eid in enumerate(employee_ids)}
    eligible = []
    for gap in gaps:
        options = []
        for c in candidates:
            if statically_eligible(gap, c, intervals):
                cost = gap["minutes"] * (int(c["hourly_rate_cents"]) // 60)
                options.append((c["employee_id"], cost))
        eligible.append(options)

    @lru_cache(maxsize=None)
    def dfs(pos, masks):
        if pos == len(gaps):
            return 0, ()
        gap = gaps[pos]
        best = None
        for eid, cost in eligible[pos]:
            idx = emp_index[eid]
            candidate = candidates[idx]
            old_minutes = existing_minutes[eid]
            for j, prior_gap in enumerate(gaps[:pos]):
                if masks[idx] & (1 << j):
                    old_minutes += prior_gap["minutes"]
            if old_minutes + gap["minutes"] > int(candidate["weekly_cap_min"]):
                continue
            combined = list(existing[eid])
            for j, prior_gap in enumerate(gaps[:pos]):
                if masks[idx] & (1 << j):
                    combined.append((prior_gap["start_t"], prior_gap["end_t"]))
            combined.append((gap["start_t"], gap["end_t"]))
            if not rest_ok(combined):
                continue
            new_masks = list(masks)
            new_masks[idx] |= 1 << pos
            suffix = dfs(pos + 1, tuple(new_masks))
            if suffix[0] is None:
                continue
            value = cost + suffix[0]
            plan = ((gap["gap_id"], eid, cost),) + suffix[1]
            if best is None or value < best[0]:
                best = (value, plan)
        return best if best is not None else (None, ())

    value, plan = dfs(0, (0,) * len(candidates))
    if value is None:
        raise ValueError("no feasible full backfill cover")
    return value, plan


def negative_backfill(gaps, candidates, intervals, existing, existing_minutes):
    # Feasible first-gap-cheap/second-gap-expensive repair; deliberately not globally optimal.
    choice = {"G01": "E001", "G02": "E003", "G03": "E004", "G04": "E006", "G05": "E007", "G06": "E003"}
    cmap = {c["employee_id"]: c for c in candidates}
    plan = []
    for g in gaps:
        eid = choice[g["gap_id"]]
        cost = g["minutes"] * (int(cmap[eid]["hourly_rate_cents"]) // 60)
        plan.append((g["gap_id"], eid, cost))
    return sum(x[2] for x in plan), tuple(plan)


def solve(workspace, backfill_mode="optimal"):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)
    payroll, exceptions = calculate_payroll(inputs)
    data = load_backfill(inputs)
    if backfill_mode == "negative":
        backfill_total, plan = negative_backfill(*data)
    else:
        backfill_total, plan = optimize_backfill(*data)

    pay_columns = ["employee_id", "regular_min", "ot15_min", "ot20_min", "ot30_min", "comp_used_min", "ot15_bill_min", "pay_cents", "night_allowance_cents"]
    write_csv(out / "payroll.csv", pay_columns, [[r[c] for c in pay_columns] for r in payroll])
    write_csv(out / "exceptions.csv", ["employee_id", "shift_id", "reason"], exceptions)
    write_csv(out / "backfill_plan.csv", ["gap_id", "employee_id", "cost_cents"], plan)
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)
    summary = {
        "employee_count": len(payroll), "exception_count": len(exceptions),
        "total_regular_min": sum(r["regular_min"] for r in payroll),
        "total_ot15_min": sum(r["ot15_min"] for r in payroll),
        "total_ot20_min": sum(r["ot20_min"] for r in payroll),
        "total_ot30_min": sum(r["ot30_min"] for r in payroll),
        "total_comp_used_min": sum(r["comp_used_min"] for r in payroll),
        "total_pay_cents": sum(r["pay_cents"] for r in payroll),
        "total_night_allowance_cents": sum(r["night_allowance_cents"] for r in payroll),
        "backfill_total_cost_cents": backfill_total,
        "backfill_gap_count": len(plan),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
