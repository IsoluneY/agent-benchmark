import csv
import json
import sys
from pathlib import Path


def solve(workspace, ignore_duplicates=True):
    inputs = workspace / "inputs"
    balances = json.loads((inputs / "accounts.json").read_text(encoding="utf-8"))
    events = json.loads((inputs / "events.json").read_text(encoding="utf-8"))
    seen, duplicates, rejected = set(), set(), set()
    for event in sorted(events, key=lambda row: row["seq"]):
        identity = event["id"]
        if identity in seen:
            duplicates.add(identity)
            if ignore_duplicates:
                continue
        seen.add(identity)
        amount = event["amount"]
        if event["type"] == "credit":
            balances[event["account"]] += amount
        else:
            source = event["from"] if event["type"] == "transfer" else event["account"]
            if balances[source] < amount:
                rejected.add(identity)
                continue
            balances[source] -= amount
            if event["type"] == "transfer":
                balances[event["to"]] += amount
    out = workspace / "out"
    out.mkdir(exist_ok=True)
    with (out / "balances.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["account", "balance_cents"])
        writer.writerows(sorted(balances.items()))
    audit = {"rejected": sorted(rejected), "duplicates": sorted(duplicates),
             "total_balance_cents": sum(balances.values())}
    (out / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
