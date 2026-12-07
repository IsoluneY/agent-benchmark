import csv, json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

root = Path(__file__).parent
claims = json.loads((root / "inputs/claims.json").read_text(encoding="utf-8"))
approvals = set(json.loads((root / "inputs/approvals.json").read_text(encoding="utf-8"))["approved"])
policy = json.loads((root / "inputs/policy.json").read_text(encoding="utf-8"))["daily_cap_cents"]
rates = {k: Decimal(v) for k, v in json.loads((root / "inputs/rates.json").read_text(encoding="utf-8")).items()}

seen_receipts = set()
used = {}  # (person, day, category) -> cents
rows = []
counts = {"paid": 0, "duplicate": 0, "unapproved": 0, "excluded": 0}
total = 0

for c in sorted(claims, key=lambda x: x["id"]):
    rid = c["id"]
    receipt = c["receipt"]
    dup = receipt in seen_receipts
    seen_receipts.add(receipt)

    if dup:
        status, pay = "duplicate", 0
    elif rid not in approvals:
        status, pay = "unapproved", 0
    elif c["category"] not in policy:
        status, pay = "excluded", 0
    else:
        status = "paid"
        cents = int((Decimal(c["amount_minor"]) * rates[c["currency"]]).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        key = (c["person"], c["day"], c["category"])
        remaining = policy[c["category"]] - used.get(key, 0)
        pay = max(0, min(cents, remaining))
        used[key] = used.get(key, 0) + pay

    counts[status] += 1
    total += pay
    rows.append((rid, pay, status))

out = root / "out"
out.mkdir(exist_ok=True)
with (out / "reimbursement.csv").open("w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["claim", "pay_cents", "status"])
    w.writerows(rows)

(out / "summary.json").write_text(
    json.dumps({"total_cents": total, "counts": counts}, ensure_ascii=False, indent=2),
    encoding="utf-8",
)

print(rows)
print(total, counts)
