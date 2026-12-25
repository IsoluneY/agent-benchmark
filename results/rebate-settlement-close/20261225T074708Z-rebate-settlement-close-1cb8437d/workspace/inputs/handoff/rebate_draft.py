"""旧版返利草稿脚本（前人遗留，口径已过时，仅供参考）。"""
import csv
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

base = Path(__file__).resolve().parents[1]

def load(name):
    with (base / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

dealers = {r["dealer_id"]: r for r in load("dealers.csv")}
changes = load("group_change.csv")
agg = {k: [0, 0] for k in dealers}
for o in load("orders.csv"):
    if o["status"] != "delivered" or not ("2026-11-01" <= o["shipped_at"][:10] < "2026-12-01"):
        continue
    g, r = agg[o["dealer_id"]]
    agg[o["dealer_id"]] = [g + int(o["gross_cents"]), r + int(o["refund_cents"])]

rows = []
for did, d in sorted(dealers.items()):
    gross, ref = agg[did]
    net = max(0, gross - ref)  # 100% return offset
    sub = int((Decimal(net) * Decimal(40) / Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    basis = max(0, net - sub)  # BUG/obsolete: subsidy deducted for all regions
    # Full progressive: whole basis taxed at highest reached rate
    rate = 200 if basis <= 100000000 else (400 if basis <= 300000000 else 600)
    reb = int((Decimal(basis) * rate / Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    reb = min(reb, 8000000)  # obsolete B uniform cap
    # obsolete group by order date of first order (simplified here as base group)
    rows.append((did, d["group_id"], d["tier"], str(basis), str(reb)))

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "draft.csv"
with out.open("w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["dealer_id", "group_id", "tier", "basis_cents", "rebate_cents"])
    w.writerows(rows)
