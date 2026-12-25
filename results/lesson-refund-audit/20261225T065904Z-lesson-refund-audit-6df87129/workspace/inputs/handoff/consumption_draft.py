"""消课与退费半成品脚本（按 B 旧口径：先赠后买、病假也扣 0.5，且混入 pending）。"""
import csv
import sys
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

base = Path(__file__).resolve().parents[1]
def load(name):
    with (base / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

students = load("students.csv")
pkgs = {r["package_id"]: int(r["service_fee_yuan"]) for r in load("packages.csv")}
# BUG: no proper signed-first dedup, just drops lesson_id after set
seen = set()
per_student = defaultdict(list)
for r in load("checkins.csv"):
    k = (r["student_id"], r["lesson_id"])
    if k in seen:
        continue
    seen.add(k)
    per_student[r["student_id"]].append(r)

out_rows = []
for st in students:
    sid = st["student_id"]
    p_rem = int(st["purchased_total_half"])
    g_rem = int(st["gift_total_half"])
    # obsolete: gift first
    for r in per_student[sid]:
        if r["lesson_type"] == "normal":
            d = 2
        elif r["lesson_type"] == "leave" and int(r["leave_advance_min"]) < 120:  # wrong 120 threshold + sick deducted
            d = 1
        else:
            d = 0
        tg = min(g_rem, d)
        g_rem -= tg
        tp = min(p_rem, d - tg)
        p_rem -= tp
    out_rows.append((sid, str(p_rem), str(g_rem)))

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "consumption_draft.csv"
with out.open("w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["student_id", "remaining_purchased_half", "remaining_gift_half"])
    w.writerows(out_rows)
