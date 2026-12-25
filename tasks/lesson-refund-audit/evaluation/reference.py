import copy
import csv
import json
import sys
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

CORRECTIONS = [("N-01", "100"), ("N-02", "500"), ("N-03", "240")]
HEADERS = {
    "consumption.csv": ["student_id", "purchased_total_half", "used_purchased_half", "used_gift_half", "leave_deduct_half", "remaining_purchased_half", "remaining_gift_half"],
    "refunds_approved.csv": ["student_id", "refund_before_penalty_cents", "penalty_cents", "refund_cents"],
    "refunds_pending.csv": ["student_id", "refund_before_penalty_cents", "penalty_cents", "refund_cents"],
}


def default_rules():
    return {
        "dedup": {"signed_preference": "teacher_signed_first", "time_priority": "earliest", "tiebreak": "checkin_id_min"},
        "normal_deduct_half": 2,
        "leave": {"advance_threshold_min": 240, "temporary_deduct_half": 1, "sick_requires_proof": True},
        "consumption_order": "purchased_then_gift",
        "consumption_sequence": "checkin_time_then_id",
        "service_fee_yuan_to_cents": 100,
        "penalty": {"threshold_numerator": 4, "threshold_denominator": 5, "strict": True, "penalty_bp": 500},
        "refund_status_split": ["approved", "pending"],
        "rounding": "half_up",
    }


def load_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def rounded(value):
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def evaluate(rules, inputs):
    inputs = Path(inputs)
    students = load_csv(inputs / "students.csv")
    packages = {r["package_id"]: int(r["service_fee_yuan"]) for r in load_csv(inputs / "packages.csv")}
    refunds = load_csv(inputs / "refunds.csv")
    groups = {}
    for row in load_csv(inputs / "checkins.csv"):
        groups.setdefault((row["student_id"], row["lesson_id"]), []).append(row)
    winners = {}
    for (sid, _lesson), rows in groups.items():
        signed = [r for r in rows if r["teacher_signed"] == "true"]
        pool = signed if signed and rules["dedup"]["signed_preference"] == "teacher_signed_first" else rows
        reverse_time = rules["dedup"]["time_priority"] == "latest"
        ordered = sorted(pool, key=lambda r: (datetime.fromisoformat(r["checkin_time"]), r["checkin_id"]), reverse=reverse_time)
        winner = ordered[0]
        winners.setdefault(sid, []).append(winner)

    consumption = []
    amounts = {}
    for student in sorted(students, key=lambda r: r["student_id"]):
        sid = student["student_id"]
        purchased = int(student["purchased_total_half"])
        gift = int(student["gift_total_half"])
        rem_p, rem_g = purchased, gift
        used_p = used_g = leave_used = 0
        records = sorted(winners.get(sid, []), key=lambda r: (datetime.fromisoformat(r["checkin_time"]), r["checkin_id"]))
        for rec in records:
            if rec["teacher_signed"] != "true" or rec["lesson_type"] == "trial":
                deduct = 0
            elif rec["lesson_type"] == "normal":
                deduct = rules["normal_deduct_half"]
            elif rec["lesson_type"] == "leave":
                leave = rules["leave"]
                if int(rec["leave_advance_min"]) >= leave["advance_threshold_min"]:
                    deduct = 0
                elif rec["leave_type"] == "sick" and leave["sick_requires_proof"] and rec["proof_no"].strip():
                    deduct = 0
                else:
                    deduct = leave["temporary_deduct_half"]
            else:
                raise ValueError("unknown lesson_type")
            if rules["consumption_order"] == "purchased_then_gift":
                take_p = min(rem_p, deduct)
                take_g = min(rem_g, deduct - take_p)
            else:
                take_g = min(rem_g, deduct)
                take_p = min(rem_p, deduct - take_g)
            rem_p -= take_p
            rem_g -= take_g
            if deduct != take_p + take_g:
                raise ValueError(f"insufficient pools for {sid}")
            used_p += take_p
            used_g += take_g
            if rec["lesson_type"] == "leave" and rec["teacher_signed"] == "true":
                leave_used += take_p + take_g
        row = {"student_id": sid, "purchased_total_half": purchased, "used_purchased_half": used_p,
               "used_gift_half": used_g, "leave_deduct_half": leave_used,
               "remaining_purchased_half": rem_p, "remaining_gift_half": rem_g}
        consumption.append(row)
        total_paid = int(student["paid_cents"]) + packages[student["package_id"]] * rules["service_fee_yuan_to_cents"]
        price = rounded(Decimal(total_paid) / purchased)
        before = rem_p * price
        penalty_rule = rules["penalty"]
        left = used_p * penalty_rule["threshold_denominator"]
        right = purchased * penalty_rule["threshold_numerator"]
        triggered = left > right if penalty_rule["strict"] else left >= right
        penalty = rounded(Decimal(before) * penalty_rule["penalty_bp"] / 10000) if triggered else 0
        amounts[sid] = {"student_id": sid, "refund_before_penalty_cents": before, "penalty_cents": penalty, "refund_cents": before - penalty}

    approved_status, pending_status = rules["refund_status_split"]
    approved = [amounts[r["student_id"]] for r in sorted(refunds, key=lambda r: r["student_id"]) if r["status"] == approved_status]
    pending = [amounts[r["student_id"]] for r in sorted(refunds, key=lambda r: r["student_id"]) if r["status"] == pending_status]
    summary = {"approved_count": len(approved), "pending_count": len(pending),
               "total_refund_cents": sum(r["refund_cents"] for r in approved),
               "total_penalty_cents": sum(r["penalty_cents"] for r in approved)}
    return {"csv": {"consumption.csv": consumption, "refunds_approved.csv": approved, "refunds_pending.csv": pending},
            "json": {"summary.json": summary}}


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def solve(workspace, dsl_override=None):
    workspace = Path(workspace)
    rules = copy.deepcopy(default_rules() if dsl_override is None else dsl_override)
    artifacts = evaluate(rules, workspace / "inputs")
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in artifacts["csv"].items():
        write_csv(out / name, HEADERS[name], rows)
    for name, value in artifacts["json"].items():
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out / "refund_rules.json").write_text(json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (out / "corrections.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["ref_id", "corrected_value"])
        writer.writerows(CORRECTIONS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
