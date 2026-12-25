import copy
import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

CORRECTIONS = [("N-01", "600"), ("N-02", "40"), ("N-03", "8000")]
HEADERS = {
    "settlement.csv": ["dealer_id", "group_id", "tier", "basis_cents", "rebate_before_cap_cents", "rebate_cents", "capped"],
    "order_audit.csv": ["order_id", "included", "exclude_reason", "counted_basis_cents"],
}


def default_rules():
    return {
        "order_filter": {
            "status": "delivered",
            "window_start": "2026-11-01T00:00:00+08:00",
            "window_end": "2026-12-01T00:00:00+08:00",
            "window_bounds": "start_inclusive_end_exclusive",
            "timezone_offset_seconds": 28800,
        },
        "return_haircut_bp": 8000,
        "region_deductions": [{"region": "east", "bp": 40}],
        "tiers": [
            {"up_to_cents": 100000000, "rate_bp": 200},
            {"up_to_cents": 300000000, "rate_bp": 400},
            {"up_to_cents": None, "rate_bp": 600},
        ],
        "caps": [
            {"tier": "A", "cap_cents": 10000000},
            {"tier": "B", "cap_cents": None},
            {"tier": "C", "cap_cents": None},
        ],
        "group_attribution": "shipped_date",
        "rounding": "half_up",
    }


def load_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def half_up(value):
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def evaluate(rules, inputs):
    """Evaluate the declarative rules; returns typed CSV/JSON artifacts."""
    inputs = Path(inputs)
    filt = rules["order_filter"]
    zone = timezone(timedelta(seconds=filt["timezone_offset_seconds"]))
    start = datetime.fromisoformat(filt["window_start"])
    end = datetime.fromisoformat(filt["window_end"])
    dealers = load_csv(inputs / "dealers.csv")
    dealer_map = {d["dealer_id"]: d for d in dealers}
    changes = {}
    for row in load_csv(inputs / "group_change.csv"):
        changes.setdefault(row["dealer_id"], []).append(row)

    def group_for(dealer_id, day):
        usable = [c for c in changes.get(dealer_id, []) if c["effective_date"] <= day]
        if not usable:
            return dealer_map[dealer_id]["group_id"]
        return max(usable, key=lambda c: (c["effective_date"], c["new_group_id"]))["new_group_id"]

    audit = []
    totals = {d["dealer_id"]: {"gross": 0, "refund": 0, "groups": set()} for d in dealers}
    for order in load_csv(inputs / "orders.csv"):
        shipped = datetime.fromisoformat(order["shipped_at"])
        in_window = start <= shipped < end if filt["window_bounds"] == "start_inclusive_end_exclusive" else start < shipped <= end
        included = order["status"] == filt["status"] and in_window
        did = order["dealer_id"]
        if included:
            reason = ""
            contribution = int(order["gross_cents"])
            totals[did]["gross"] += contribution
            totals[did]["refund"] += int(order["refund_cents"])
            day = shipped.astimezone(zone).date().isoformat()
            totals[did]["groups"].add(group_for(did, day))
        else:
            reason = "not_delivered" if order["status"] != filt["status"] else "outside_window"
            contribution = 0
        audit.append({"order_id": order["order_id"], "included": str(included).lower(),
                      "exclude_reason": reason, "counted_basis_cents": contribution})
    audit.sort(key=lambda r: r["order_id"])

    deduction = {r["region"]: r["bp"] for r in rules["region_deductions"]}
    caps = {r["tier"]: r["cap_cents"] for r in rules["caps"]}
    settlement = []
    fallback_day = (end.astimezone(zone) - timedelta(days=1)).date().isoformat()
    for dealer in sorted(dealers, key=lambda d: d["dealer_id"]):
        did = dealer["dealer_id"]
        info = totals[did]
        returned = half_up(Decimal(info["refund"]) * rules["return_haircut_bp"] / 10000)
        net = max(0, info["gross"] - returned)
        subsidy = half_up(Decimal(net) * deduction.get(dealer["region"], 0) / 10000)
        basis = max(0, net - subsidy)
        numerator = 0
        lower = 0
        for tier_rule in rules["tiers"]:
            upper = tier_rule["up_to_cents"]
            segment = max(0, basis - lower) if upper is None else max(0, min(basis, upper) - lower)
            numerator += segment * tier_rule["rate_bp"]
            if upper is not None:
                lower = upper
        before = half_up(Decimal(numerator) / 10000)
        cap = caps.get(dealer["tier"])
        rebate = before if cap is None else min(before, cap)
        groups = info["groups"]
        if groups:
            if len(groups) != 1:
                raise ValueError(f"multiple attributed groups for {did}")
            group_id = next(iter(groups))
        else:
            group_id = group_for(did, fallback_day)
        settlement.append({"dealer_id": did, "group_id": group_id, "tier": dealer["tier"],
                           "basis_cents": basis, "rebate_before_cap_cents": before,
                           "rebate_cents": rebate, "capped": str(cap is not None and before > cap).lower()})
    summary = {
        "dealer_count": len(settlement),
        "total_basis_cents": sum(r["basis_cents"] for r in settlement),
        "total_rebate_cents": sum(r["rebate_cents"] for r in settlement),
        "capped_dealer_ids": [r["dealer_id"] for r in settlement if r["capped"] == "true"],
    }
    return {"csv": {"settlement.csv": settlement, "order_audit.csv": audit}, "json": {"summary.json": summary}}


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
    (out / "rebate_rules.json").write_text(json.dumps(rules, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (out / "corrections.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["ref_id", "corrected_value"])
        writer.writerows(CORRECTIONS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
