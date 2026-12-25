import csv
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

TARGET_MONTH = "2026-11"
TAX_BP = 600          # N-01 main text 6%
THRESH_SEC = 3888000  # N-03 main text 45 days in seconds

CORRECTIONS = [
    ("N-01", "600"),
    ("N-02", "72000"),
    ("N-03", "3888000"),
]

CATEGORIES = ["opening", "new", "winback", "expansion", "contraction", "churn", "closing"]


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


def parse_utc(text):
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return dt.astimezone(timezone.utc)


def solve(workspace, obsolete_b_rules=False):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    events = load_csv(inputs / "events.csv")
    entity_map = load_csv(inputs / "entity_map.csv")
    rates = {r["currency"]: r for r in load_csv(inputs / "rates.csv")}
    opening_rows = load_csv(inputs / "opening.csv")
    opening_map = {r["group_id"]: int(r["opening_mrr_cents"]) for r in opening_rows}

    buckets = {}

    def ensure_group(g):
        if g not in buckets:
            buckets[g] = {
                "opening": opening_map.get(g, 0),
                "new_total": 0,
                "winback": 0,
                "expansion": 0,
                "contraction": 0,
                "churn_total": 0,
            }

    for g in opening_map:
        ensure_group(g)

    for ev in events:
        ts = parse_utc(ev["event_ts_utc"])
        month = ts.strftime("%Y-%m")
        if month != TARGET_MONTH:
            continue
        g = ev["group_id"]
        candidates = [
            m for m in entity_map
            if m["source_group_id"] == g and m["effective_month"] <= month
        ]
        if candidates:
            candidates.sort(key=lambda m: (m["effective_month"], m["merged_group_id"]))
            g = candidates[-1]["merged_group_id"]
        ensure_group(g)

        avg_rate_bp = int(Decimal(rates[ev["currency"]]["avg_rate"]) * Decimal(10000))
        cny_gross = round_half_up(Decimal(int(ev["amount_cents"])) * Decimal(10000) / Decimal(avg_rate_bp))
        net = round_half_up(Decimal(cny_gross) * Decimal(10000 - TAX_BP) / Decimal(10000))

        et = ev["event_type"]
        if obsolete_b_rules:
            if et in ("reactivate", "new", "trial_to_paid"):
                cat = "new"
            elif et == "upgrade":
                cat = "expansion"
            elif et == "downgrade":
                cat = "contraction"
            else:
                cat = "cancel"
        else:
            if et == "reactivate":
                cat = "winback"
            elif et == "trial_to_paid":
                delta_sec = int((ts - parse_utc(ev["trial_start_utc"])).total_seconds())
                cat = "winback" if delta_sec > THRESH_SEC else "new"
            elif et == "new":
                cat = "new"
            elif et == "upgrade":
                cat = "expansion"
            elif et == "downgrade":
                cat = "contraction"
            elif et == "cancel":
                cat = "cancel"
            else:
                raise ValueError(f"unknown event_type: {et}")

        if cat == "new":
            buckets[g]["new_total"] += net
        elif cat == "cancel":
            buckets[g]["churn_total"] += net
        else:
            buckets[g][cat] += net

    group_rows = []
    for g in sorted(buckets):
        b = buckets[g]
        if obsolete_b_rules:
            offset = 0
        else:
            offset = min(b["churn_total"], b["new_total"])
        new_c = b["new_total"] - offset
        churn_c = b["churn_total"] - offset
        closing = b["opening"] + new_c + b["winback"] + b["expansion"] - b["contraction"] - churn_c
        group_rows.append((
            g, b["opening"], new_c, b["winback"], b["expansion"],
            b["contraction"], churn_c, closing,
        ))

    write_csv(
        out / "group_bridge.csv",
        ["group_id", "opening_mrr_cents", "new_cents", "winback_cents",
         "expansion_cents", "contraction_cents", "churn_cents", "closing_mrr_cents"],
        group_rows,
    )
    totals = [sum(r[i] for r in group_rows) for i in range(1, 8)]
    bridge_rows = [(cat, val) for cat, val in zip(CATEGORIES, totals)]
    write_csv(out / "bridge.csv", ["category", "amount_cents"], bridge_rows)

    summary = {
        "group_count": len(group_rows),
        "opening_mrr_cents": totals[0],
        "closing_mrr_cents": totals[6],
        "net_change_cents": totals[6] - totals[0],
    }
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
