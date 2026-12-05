import csv
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path


CUTOFF = "2026-11-30T10:15:00Z"
DEPOTS = {"E": "east", "East Hub": "east", "W": "west", "West Hub": "west"}


def load_csv(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def cents(value):
    return int(Decimal(value) * 100)


def solve(workspace, apply_west_revision=True):
    inputs = workspace / "inputs"
    events = {}
    for event in sorted(load_csv(inputs / "dispatch.csv"), key=lambda row: row["event_utc"]):
        if event["event_utc"] <= CUTOFF:
            events[event["shipment_id"]] = event

    quotes = sorted(load_csv(inputs / "quotes.csv"), key=lambda row: row["shipment_id"])
    counts = Counter(pay=0, review=0, not_dispatched=0)
    rows = []
    for quote in quotes:
        shipment = quote["shipment_id"]
        depot = DEPOTS[quote["depot"]]
        event = events.get(shipment)
        approved = 0
        status = "not_dispatched"
        if event and event["status"] == "dispatched":
            agreed = cents(event["agreed_usd"])
            gap = abs(cents(quote["quoted_usd"]) - agreed)
            limit = 199 if depot == "west" and apply_west_revision else 200
            status = "pay" if gap <= limit else "review"
            if status == "pay":
                approved = agreed
        counts[status] += 1
        rows.append((shipment, depot, status, approved))

    out = workspace / "out"
    out.mkdir(exist_ok=True)
    with (out / "reconciliation.csv").open("w", encoding="utf-8", newline="") as destination:
        writer = csv.writer(destination)
        writer.writerow(("shipment_id", "depot", "status", "approved_cents"))
        writer.writerows(rows)

    quoted_ids = {quote["shipment_id"] for quote in quotes}
    summary = {
        "cutoff_utc": CUTOFF,
        "counts": dict(counts),
        "payable_cents": sum(row[3] for row in rows),
        "unmatched_dispatch_ids": sorted(
            shipment for shipment in events.keys() - quoted_ids
            if events[shipment]["status"] == "dispatched"
        ),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
