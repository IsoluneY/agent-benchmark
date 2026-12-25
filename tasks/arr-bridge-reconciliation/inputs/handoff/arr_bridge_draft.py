"""MRR 桥接半成品脚本（沿用 B 简化分类与月末汇率，另有漏税/时区等错误）。"""
import csv
import sys
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

base = Path(__file__).resolve().parents[1]
def load(name):
    with (base / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

rates = {r["currency"]: r for r in load("rates.csv")}
opening = {r["group_id"]: int(r["opening_mrr_cents"]) for r in load("opening.csv")}
# BUG: maps by string prefix UTC+8 naive slice and ignores entity_map
sums = defaultdict(int)
for e in load("events.csv"):
    # wrong month filter: naive first 7 chars shifted mentally
    if not e["event_ts_utc"].startswith("2026-11"):
        continue
    r = rates[e["currency"]]
    # wrong: uses eom_rate and wrong 60 bp tax assumption from rumor
    rate_bp = int(Decimal(r["eom_rate"]) * 10000)
    cny = int((Decimal(int(e["amount_cents"])) * 10000 / rate_bp).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    net = int((Decimal(cny) * Decimal(10000 - 60) / Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    et = e["event_type"]
    cat = "new" if et in ("new", "trial_to_paid", "reactivate") else (
        "expansion" if et == "upgrade" else ("contraction" if et == "downgrade" else "churn"))
    sums[cat] += net

opening_total = sum(opening.values())
closing = opening_total + sums["new"] + sums["expansion"] - sums["contraction"] - sums["churn"]
out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "bridge_draft.csv"
with out.open("w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["category", "amount_cents"])
    for k, v in [("opening", opening_total), ("new", sums["new"]), ("winback", 0),
                 ("expansion", sums["expansion"]), ("contraction", sums["contraction"]),
                 ("churn", sums["churn"]), ("closing", closing)]:
        w.writerow([k, str(v)])
