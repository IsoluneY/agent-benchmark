import csv
import json
import sys
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

THRESH_MIN = 240  # N-03 main text 4 hours in minutes
YUAN_TO_CENTS = 100  # N-01 main text 1 yuan = 100 cents
PEN_BP = 500  # N-02 main text 5% in bp

CORRECTIONS = [
    ("N-01", "100"),
    ("N-02", "500"),
    ("N-03", "240"),
]


def load_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def round_half_up(value):
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def parse_time(text):
    return datetime.fromisoformat(text)


def solve(workspace, wrong_sick_exemption=False):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    students = load_csv(inputs / "students.csv")
    packages = {r["package_id"]: int(r["service_fee_yuan"]) for r in load_csv(inputs / "packages.csv")}
    checkins = load_csv(inputs / "checkins.csv")
    refunds = load_csv(inputs / "refunds.csv")

    grouped = {}
    for r in checkins:
        grouped.setdefault((r["student_id"], r["lesson_id"]), []).append(r)

    winners_by_student = {}
    for (sid, _lid), rows in grouped.items():
        signed = [r for r in rows if r["teacher_signed"] == "true"]
        pool = signed if signed else rows
        winner = min(pool, key=lambda r: (parse_time(r["checkin_time"]), r["checkin_id"]))
        winners_by_student.setdefault(sid, []).append(winner)

    consumption = {}
    refund_calc = {}
    for st in students:
        sid = st["student_id"]
        p_total = int(st["purchased_total_half"])
        g_total = int(st["gift_total_half"])
        rem_p = p_total
        rem_g = g_total
        used_p = 0
        used_g = 0
        leave_d = 0
        recs = sorted(
            winners_by_student.get(sid, []),
            key=lambda r: (parse_time(r["checkin_time"]), r["checkin_id"]),
        )
        for rec in recs:
            if rec["teacher_signed"] != "true" or rec["lesson_type"] == "trial":
                d = 0
            elif rec["lesson_type"] == "normal":
                d = 2
            elif rec["lesson_type"] == "leave":
                adv = int(rec["leave_advance_min"])
                if adv >= THRESH_MIN:
                    d = 0
                elif (not wrong_sick_exemption and rec["leave_type"] == "sick"
                      and rec["proof_no"].strip() != ""):
                    d = 0
                else:
                    d = 1
            else:
                raise ValueError(f"unknown lesson_type {rec['lesson_type']}")
            take_p = min(rem_p, d)
            rem_p -= take_p
            rest = d - take_p
            take_g = min(rem_g, rest)
            rem_g -= take_g
            assert rest - take_g == 0, f"pool overflow for {sid}"
            used_p += take_p
            used_g += take_g
            if rec["lesson_type"] == "leave" and rec["teacher_signed"] == "true":
                leave_d += take_p + take_g

        consumption[sid] = (p_total, used_p, used_g, leave_d, rem_p, rem_g)

        fee_cents = packages[st["package_id"]] * YUAN_TO_CENTS
        total_paid = int(st["paid_cents"]) + fee_cents
        half_price = round_half_up(Decimal(total_paid) / Decimal(p_total))
        before_pen = rem_p * half_price
        triggered = used_p * 5 > p_total * 4
        penalty = round_half_up(Decimal(before_pen) * Decimal(PEN_BP) / Decimal(10000)) if triggered else 0
        refund_calc[sid] = (before_pen, penalty, before_pen - penalty)

    write_csv(
        out / "consumption.csv",
        ["student_id", "purchased_total_half", "used_purchased_half", "used_gift_half",
         "leave_deduct_half", "remaining_purchased_half", "remaining_gift_half"],
        [(sid,) + consumption[sid] for sid in sorted(consumption)],
    )

    approved_ids = sorted(r["student_id"] for r in refunds if r["status"] == "approved")
    pending_ids = sorted(r["student_id"] for r in refunds if r["status"] == "pending")
    write_csv(
        out / "refunds_approved.csv",
        ["student_id", "refund_before_penalty_cents", "penalty_cents", "refund_cents"],
        [(sid,) + refund_calc[sid] for sid in approved_ids],
    )
    write_csv(
        out / "refunds_pending.csv",
        ["student_id", "refund_before_penalty_cents", "penalty_cents", "refund_cents"],
        [(sid,) + refund_calc[sid] for sid in pending_ids],
    )
    summary = {
        "approved_count": len(approved_ids),
        "pending_count": len(pending_ids),
        "total_refund_cents": sum(refund_calc[sid][2] for sid in approved_ids),
        "total_penalty_cents": sum(refund_calc[sid][1] for sid in approved_ids),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
