import csv
import json
import sys
from pathlib import Path


def solve(workspace, allow_stale_resurrection=False):
    inputs = workspace / "inputs"
    snapshot = json.loads((inputs / "snapshot.json").read_text(encoding="utf-8"))
    changes = json.loads((inputs / "changes.json").read_text(encoding="utf-8"))
    winners = {row["key"]: {**row, "seq": 0, "op": "upsert", "id": None} for row in snapshot}
    for change in changes:
        previous = winners.get(change["key"])
        newer = previous is None or (change["version"], change["seq"]) > (previous["version"], previous["seq"])
        stale_after_delete = allow_stale_resurrection and previous and previous["op"] == "delete" and change["op"] == "upsert"
        if newer or stale_after_delete:
            winners[change["key"]] = dict(change)
    out = workspace / "out"
    out.mkdir(exist_ok=True)
    rows, tombstones = [], []
    for key, row in sorted(winners.items()):
        if row["op"] == "delete":
            tombstones.append({"key": key, "version": row["version"]})
        else:
            rows.append([key, row["version"], row["value"]])
    with (out / "snapshot.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["key", "version", "value"])
        writer.writerows(rows)
    winner_ids = {row["id"] for row in winners.values() if row["id"] is not None}
    audit = {"tombstones": tombstones, "discarded_change_ids": sorted(row["id"] for row in changes if row["id"] not in winner_ids)}
    (out / "audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
