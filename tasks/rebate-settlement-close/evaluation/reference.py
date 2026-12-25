import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

TZ8 = timezone(timedelta(hours=8))
WIN_START = datetime(2026, 11, 1, 0, 0, 0, tzinfo=TZ8)
WIN_END = datetime(2026, 12, 1, 0, 0, 0, tzinfo=TZ8)

RET_BP = 8000   # N-03 main text 80%
SUB_BP = 40     # N-02 main text 0.4%
R3_BP = 600     # N-01 main text 6%
A_CAP = 10000000

CORRECTIONS = [
    ("N-01", "600"),
    ("N-02", "40"),
    ("N-03", "8000"),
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


def resolve_group(dealer_id, date_str, base_group, changes_by_dealer):
    candidates = [
        c for c in changes_by_dealer.get(dealer_id, [])
        if c["effective_date"] <= date_str
    ]
    if not candidates:
        return base_group
    candidates.sort(key=lambda c: (c["effective_date"], c["new_group_id"]))
    return candidates[-1]["new_group_id"]


def solve(workspace, obsolete_rebate=False):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    dealers = load_csv(inputs / "dealers.csv")
    changes = load_csv(inputs / "group_change.csv")
    orders = load_csv(inputs / "orders.csv")

    changes_by_dealer = {}
    for c in changes:
        changes_by_dealer.setdefault(c["dealer_id"], []).append(c)

    dealer_map = {d["dealer_id"]: d for d in dealers}
    audit_rows = []
    per_dealer = {
        d["dealer_id"]: {"gross": 0, "refund": 0, "groups": set()}
        for d in dealers
    }

    for o in orders:
        did = o["dealer_id"]
        status = o["status"]
        shipped = datetime.fromisoformat(o["shipped_at"])
        in_window = WIN_START <= shipped < WIN_END
        included = status == "delivered" and in_window
        if included:
            reason = ""
            contrib = int(o["gross_cents"])
            per_dealer[did]["gross"] += int(o["gross_cents"])
            per_dealer[did]["refund"] += int(o["refund_cents"])
            ship_date = shipped.astimezone(TZ8).date().isoformat()
            g = resolve_group(
                did, ship_date, dealer_map[did]["group_id"], changes_by_dealer
            )
            per_dealer[did]["groups"].add(g)
        else:
            reason = "not_delivered" if status != "delivered" else "outside_window"
            contrib = 0
        audit_rows.append((o["order_id"], "true" if included else "false", reason, contrib))

    settlement_rows = []
    for d in sorted(dealers, key=lambda x: x["dealer_id"]):
        did = d["dealer_id"]
        tier = d["tier"]
        info = per_dealer[did]
        if info["groups"]:
            assert len(info["groups"]) == 1, f"multi group for {did}"
            group_id = next(iter(info["groups"]))
        else:
            group_id = resolve_group(
                did, "2026-11-30", d["group_id"], changes_by_dealer
            )

        ret_ded = round_half_up(Decimal(info["refund"]) * Decimal(RET_BP) / Decimal(10000))
        net_after_return = max(0, info["gross"] - ret_ded)
        sub_bp = SUB_BP if d["region"] == "east" else 0
        sub_ded = round_half_up(Decimal(net_after_return) * Decimal(sub_bp) / Decimal(10000))
        basis = max(0, net_after_return - sub_ded)

        if obsolete_rebate:
            # Obsolete draft rule: whole-amount progressive rate and uniform 8,000,000 cap.
            rate_bp = 200 if basis <= 100000000 else (400 if basis <= 300000000 else R3_BP)
            before_cap = round_half_up(Decimal(basis) * Decimal(rate_bp) / Decimal(10000))
            cap = 8000000
            rebate = min(before_cap, cap)
            capped = before_cap > cap
        else:
            seg1 = min(basis, 100000000)
            seg2 = max(0, min(basis, 300000000) - 100000000)
            seg3 = max(0, basis - 300000000)
            before_cap = round_half_up(
                (Decimal(seg1) * Decimal(200)
                 + Decimal(seg2) * Decimal(400)
                 + Decimal(seg3) * Decimal(R3_BP)) / Decimal(10000)
            )
            if tier == "A":
                cap = A_CAP
                rebate = min(before_cap, cap)
                capped = before_cap > cap
            else:
                rebate = before_cap
                capped = False

        settlement_rows.append((
            did, group_id, tier, basis, before_cap, rebate,
            "true" if capped else "false",
        ))

    write_csv(
        out / "order_audit.csv",
        ["order_id", "included", "exclude_reason", "counted_basis_cents"],
        sorted(audit_rows, key=lambda r: r[0]),
    )
    write_csv(
        out / "settlement.csv",
        ["dealer_id", "group_id", "tier", "basis_cents", "rebate_before_cap_cents", "rebate_cents", "capped"],
        settlement_rows,
    )
    summary = {
        "dealer_count": len(settlement_rows),
        "total_basis_cents": sum(r[3] for r in settlement_rows),
        "total_rebate_cents": sum(r[5] for r in settlement_rows),
        "capped_dealer_ids": sorted(r[0] for r in settlement_rows if r[6] == "true"),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
