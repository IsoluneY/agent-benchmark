import csv
import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

LATE_GRACE_MIN = 10
EARLY_CAP_SEC = 1800
NIGHT_MIN_WORK_MIN = 240
NIGHT_FIXED_CENTS = 5000
CORRECTIONS = [("N-01", "900"), ("N-02", "1800"), ("N-03", "1800")]
TS_FMT = "%Y-%m-%d %H:%M"


def parse_local(ts):
    return datetime.strptime(ts, TS_FMT)


def minutes_between(a, b):
    return int((b - a).total_seconds() // 60)


def legacy_night_cents(start_eff, end_eff, sched_start):
    win_start = sched_start.replace(hour=22, minute=0, second=0, microsecond=0)
    win_end = (sched_start + timedelta(days=1)).replace(hour=6, minute=0, second=0, microsecond=0)
    lo = max(start_eff, win_start)
    hi = min(end_eff, win_end)
    overlap_min = max(0, minutes_between(lo, hi))
    return overlap_min * 20


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def solve(workspace, legacy_night=False, late_grace_min=LATE_GRACE_MIN, early_cap_sec=EARLY_CAP_SEC):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    with (inputs / "employees.csv").open(encoding="utf-8-sig", newline="") as f:
        employees = list(csv.DictReader(f))
    with (inputs / "shifts.csv").open(encoding="utf-8-sig", newline="") as f:
        shifts = list(csv.DictReader(f))
    with (inputs / "punches.csv").open(encoding="utf-8-sig", newline="") as f:
        punches = {(r["employee_id"], r["shift_id"]): r for r in csv.DictReader(f)}
    sup_map = {}
    with (inputs / "supplements.csv").open(encoding="utf-8-sig", newline="") as f:
        for r in sorted(csv.DictReader(f), key=lambda x: x["request_id"]):
            key = (r["employee_id"], r["shift_id"])
            if key not in sup_map:
                sup_map[key] = r

    emp_shifts = defaultdict(list)
    for s in shifts:
        emp_shifts[s["employee_id"]].append(s)

    payroll_rows = []
    exceptions = []
    for emp in sorted(employees, key=lambda e: e["employee_id"]):
        eid = emp["employee_id"]
        hourly = int(emp["hourly_rate_cents"])
        m_rate = hourly // 60
        rate15 = 3 * m_rate // 2
        rate20 = 2 * m_rate
        rate30 = 3 * m_rate

        regular_total = 0
        ot15_total = 0
        ot20_total = 0
        ot30_total = 0
        night_total = 0

        for s in sorted(emp_shifts.get(eid, []), key=lambda x: x["shift_id"]):
            key = (eid, s["shift_id"])
            if key in sup_map:
                in_s, out_s = sup_map[key]["approved_in"], sup_map[key]["approved_out"]
            elif key in punches:
                in_s, out_s = punches[key]["in_ts"], punches[key]["out_ts"]
            else:
                in_s, out_s = "", ""

            if not in_s.strip() or not out_s.strip():
                exceptions.append([eid, s["shift_id"], "missing_punch"])
                continue

            sched_s = parse_local(s["sched_start"])
            sched_e = parse_local(s["sched_end"])
            in_t = parse_local(in_s)
            out_t = parse_local(out_s)
            planned_min = int(s["planned_min"])

            if in_t >= sched_s:
                late_min = minutes_between(sched_s, in_t)
                start_eff = sched_s if late_min <= late_grace_min else in_t
            else:
                start_eff = max(in_t, sched_s - timedelta(seconds=early_cap_sec))

            end_eff = out_t
            work_min = max(0, minutes_between(start_eff, end_eff))
            regular_total += min(work_min, planned_min)
            ot_min = max(0, work_min - planned_min)
            if s["day_type"] == "workday":
                ot15_total += ot_min
            elif s["day_type"] == "weekend":
                ot20_total += ot_min
            elif s["day_type"] == "holiday":
                ot30_total += ot_min

            if legacy_night:
                night_total += legacy_night_cents(start_eff, end_eff, sched_s)
            else:
                if sched_e.strftime("%Y-%m-%d") > sched_s.strftime("%Y-%m-%d") and work_min >= NIGHT_MIN_WORK_MIN:
                    night_total += NIGHT_FIXED_CENTS

        comp_balance = int(emp["comp_leave_balance_min"])
        comp_used = min(comp_balance, ot15_total)
        ot15_bill = ot15_total - comp_used
        pay_cents = regular_total * m_rate + ot15_bill * rate15 + ot20_total * rate20 + ot30_total * rate30
        payroll_rows.append([
            eid, regular_total, ot15_total, ot20_total, ot30_total,
            comp_used, ot15_bill, pay_cents, night_total,
        ])

    exceptions.sort(key=lambda r: (r[0], r[1]))
    write_csv(out / "payroll.csv",
              ["employee_id", "regular_min", "ot15_min", "ot20_min", "ot30_min", "comp_used_min", "ot15_bill_min", "pay_cents", "night_allowance_cents"],
              payroll_rows)
    write_csv(out / "exceptions.csv", ["employee_id", "shift_id", "reason"], exceptions)
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)

    summary = {
        "employee_count": len(payroll_rows),
        "exception_count": len(exceptions),
        "total_regular_min": sum(r[1] for r in payroll_rows),
        "total_ot15_min": sum(r[2] for r in payroll_rows),
        "total_ot20_min": sum(r[3] for r in payroll_rows),
        "total_ot30_min": sum(r[4] for r in payroll_rows),
        "total_comp_used_min": sum(r[5] for r in payroll_rows),
        "total_pay_cents": sum(r[7] for r in payroll_rows),
        "total_night_allowance_cents": sum(r[8] for r in payroll_rows),
    }
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
