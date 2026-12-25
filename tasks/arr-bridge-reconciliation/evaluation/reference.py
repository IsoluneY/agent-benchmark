import csv
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


PERIOD_START = "2026-11-01T00:00:00Z"
CHECKPOINT = "2026-12-01T00:00:00Z"
TARGET_MONTH = "2026-11"
TAX_BP = 600
THRESH_SEC = 45 * 86400
NORMAL_TYPES = {"new", "trial_to_paid", "upgrade", "downgrade", "cancel", "reactivate"}
CATEGORIES = ["opening", "new", "winback", "expansion", "contraction", "churn", "adjustment", "closing"]
GROUP_COLUMNS = [
    "group_id", "opening_mrr_cents", "new_cents", "winback_cents", "expansion_cents",
    "contraction_cents", "churn_cents", "adjustment_cents", "closing_mrr_cents",
]
CORRECTIONS = [("N-01", "600"), ("N-02", "72000"), ("N-03", "3888000")]


def load_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        writerows = [[r[c] for c in header] for r in rows] if rows and isinstance(rows[0], dict) else rows
        w.writerows(writerows)


def round_half_up(value):
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def parse_utc(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def replay(inputs, partial_as_full=False):
    inputs = Path(inputs)
    raw_events = load_csv(inputs / "events.csv")
    for ev in raw_events:
        ev["_ts"] = parse_utc(ev["ts_utc"])
    raw_by_id = {ev["event_id"]: ev for ev in raw_events}
    if len(raw_by_id) != len(raw_events):
        raise ValueError("event_id must be unique")

    # The checkpoint is applied first. Post-checkpoint deliveries have no effect whatsoever.
    before_checkpoint = [ev for ev in raw_events if ev["ts_utc"] < CHECKPOINT]
    selected_by_key = {}
    for ev in sorted(before_checkpoint, key=lambda e: (e["dedup_key"], e["ts_utc"], e["event_id"])):
        selected_by_key.setdefault(ev["dedup_key"], ev)
    selected_ids = {id(ev) for ev in selected_by_key.values()}
    ignored_duplicate_ids = sorted(ev["event_id"] for ev in before_checkpoint if id(ev) not in selected_ids)

    rates = {r["currency"]: r for r in load_csv(inputs / "rates.csv")}
    entity_map = load_csv(inputs / "entity_map.csv")
    opening_map = {r["group_id"]: int(r["opening_mrr_cents"]) for r in load_csv(inputs / "opening.csv")}
    buckets = {}

    def ensure_group(group):
        if group not in buckets:
            buckets[group] = {
                "opening": opening_map.get(group, 0), "new_total": 0, "churn_total": 0,
                "winback": 0, "expansion": 0, "contraction": 0, "adjustment": 0,
            }
        return buckets[group]

    for group in opening_map:
        ensure_group(group)

    def normalize_group(entity_id):
        candidates = [m for m in entity_map if m["source_group_id"] == entity_id and m["effective_month"] <= TARGET_MONTH]
        if not candidates:
            return entity_id
        chosen = max(candidates, key=lambda m: (m["effective_month"], m["merged_group_id"]))
        return chosen["merged_group_id"]

    def net_cents(ev):
        avg_rate_bp = int(Decimal(rates[ev["currency"]]["avg_rate"]) * Decimal(10000))
        foreign_cents = int(ev["amount_cents"])
        cny_gross = round_half_up(Decimal(foreign_cents) * Decimal(10000) / Decimal(avg_rate_bp))
        return round_half_up(Decimal(cny_gross) * Decimal(10000 - TAX_BP) / Decimal(10000))

    current = [ev for ev in selected_by_key.values() if PERIOD_START <= ev["ts_utc"] < CHECKPOINT]
    current.sort(key=lambda e: (e["ts_utc"], e["event_id"]))
    processed = {}
    rejected = []
    applied_reversals = []

    for ev in current:
        event_type = ev["event_type"]
        if event_type == "reversal":
            target = raw_by_id.get(ev["target_event_id"])
            reason = None
            if target is None:
                reason = "unknown_target"
            elif target["event_type"] not in NORMAL_TYPES:
                reason = "invalid_target_type"
            elif target["event_id"] not in processed:
                # Covers historical/future targets, duplicate deliveries not selected, and not-yet-replayed targets.
                reason = "out_of_period_target"
            else:
                target_state = processed[target["event_id"]]
                if ev["reversal_kind"] == "partial":
                    if ev["currency"] != target["currency"]:
                        raise ValueError(f"partial reversal currency differs from target: {ev['event_id']}")
                    requested = net_cents(ev)
                    if requested <= 0 or requested > target_state["remaining"]:
                        reason = "amount_exceeds_remaining"
                elif ev["reversal_kind"] != "full":
                    raise ValueError(f"unknown reversal_kind: {ev['reversal_kind']}")
            if reason is not None:
                rejected.append({"event_id": ev["event_id"], "reason": reason})
                continue

            target_state = processed[target["event_id"]]
            if ev["reversal_kind"] == "full":
                amount = target_state["remaining"]
            elif partial_as_full:
                # Negative mode: validate the partial request, then incorrectly withdraw all remaining value.
                amount = target_state["remaining"]
            else:
                amount = requested
            buckets[target_state["group"]][target_state["category"]] -= amount
            target_state["remaining"] -= amount
            applied_reversals.append({
                "event_id": ev["event_id"], "target_event_id": target["event_id"],
                "amount_cents": amount, "target_remaining_cents": target_state["remaining"],
            })
            continue

        group = normalize_group(ev["entity_id"])
        bucket = ensure_group(group)
        net = net_cents(ev)
        if event_type == "compensation":
            bucket["adjustment"] += net
            continue
        if event_type not in NORMAL_TYPES:
            raise ValueError(f"unknown event_type: {event_type}")

        if event_type == "reactivate":
            category = "winback"
        elif event_type == "trial_to_paid":
            delta_sec = int((ev["_ts"] - parse_utc(ev["trial_start_utc"])).total_seconds())
            category = "winback" if delta_sec > THRESH_SEC else "new_total"
        elif event_type == "new":
            category = "new_total"
        elif event_type == "upgrade":
            category = "expansion"
        elif event_type == "downgrade":
            category = "contraction"
        else:
            category = "churn_total"
        bucket[category] += net
        processed[ev["event_id"]] = {
            "group": group, "category": category, "remaining": net, "currency": ev["currency"],
        }

    group_rows = []
    raw_group_totals = []
    for group in sorted(buckets):
        b = buckets[group]
        raw_group_totals.append({
            "group_id": group, "new_total_cents": b["new_total"], "churn_total_cents": b["churn_total"],
            "winback_cents": b["winback"], "expansion_cents": b["expansion"],
            "contraction_cents": b["contraction"], "adjustment_cents": b["adjustment"],
        })
        offset = min(b["churn_total"], b["new_total"]) if b["churn_total"] > 0 and b["new_total"] > 0 else 0
        new_cents = b["new_total"] - offset
        churn_cents = b["churn_total"] - offset
        closing = b["opening"] + new_cents + b["winback"] + b["expansion"] + b["adjustment"] - b["contraction"] - churn_cents
        group_rows.append({
            "group_id": group, "opening_mrr_cents": b["opening"], "new_cents": new_cents,
            "winback_cents": b["winback"], "expansion_cents": b["expansion"],
            "contraction_cents": b["contraction"], "churn_cents": churn_cents,
            "adjustment_cents": b["adjustment"], "closing_mrr_cents": closing,
        })

    sum_columns = {
        "opening": "opening_mrr_cents", "new": "new_cents", "winback": "winback_cents",
        "expansion": "expansion_cents", "contraction": "contraction_cents", "churn": "churn_cents",
        "adjustment": "adjustment_cents", "closing": "closing_mrr_cents",
    }
    bridge_rows = [{"category": cat, "amount_cents": sum(r[col] for r in group_rows)} for cat, col in sum_columns.items()]
    opening_total = sum(r["opening_mrr_cents"] for r in group_rows)
    closing_total = sum(r["closing_mrr_cents"] for r in group_rows)
    summary = {
        "group_count": len(group_rows), "opening_mrr_cents": opening_total,
        "closing_mrr_cents": closing_total, "net_change_cents": closing_total - opening_total,
        "rejected_count": len(rejected),
    }
    return {
        "csv": {"bridge.csv": bridge_rows, "group_bridge.csv": group_rows, "rejected_events.csv": rejected},
        "json": {"summary.json": summary},
        "diagnostics": {
            "dedup_selected": {key: selected_by_key[key]["event_id"] for key in sorted(selected_by_key)},
            "ignored_duplicate_ids": ignored_duplicate_ids,
            "applied_reversals": applied_reversals,
            "raw_group_totals": raw_group_totals,
            "remaining_net_cents": {event_id: state["remaining"] for event_id, state in sorted(processed.items())},
        },
    }


def solve(workspace, partial_as_full=False):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)
    result = replay(inputs, partial_as_full=partial_as_full)
    write_csv(out / "bridge.csv", ["category", "amount_cents"], result["csv"]["bridge.csv"])
    write_csv(out / "group_bridge.csv", GROUP_COLUMNS, result["csv"]["group_bridge.csv"])
    write_csv(out / "rejected_events.csv", ["event_id", "reason"], result["csv"]["rejected_events.csv"])
    (out / "summary.json").write_text(json.dumps(result["json"]["summary.json"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)
    return result


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
