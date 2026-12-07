import csv
import json
import sys
from pathlib import Path


def solve(workspace, complete_rollback=True):
    inputs = workspace / "inputs"
    source = json.loads((inputs / "services.json").read_text(encoding="utf-8"))
    transactions = json.loads((inputs / "transactions.json").read_text(encoding="utf-8"))
    current = dict(source["versions"])
    committed, rolled_back = [], []
    for transaction in sorted(transactions, key=lambda row: row["seq"]):
        candidate = {**current, **transaction["set"]}
        broken = any(candidate[dep["service"]] >= dep["version_at_least"]
                     and candidate[dep["requires"]] < dep["requires_at_least"]
                     for dep in source["dependencies"])
        reason = "health" if not transaction["healthy"] else "dependency" if broken else None
        if reason:
            rolled_back.append({"id": transaction["id"], "reason": reason})
            if not complete_rollback and reason == "health":
                # Plausible defect: only undo the final changed service.
                partial = dict(candidate)
                last = next(reversed(transaction["set"]))
                partial[last] = current[last]
                current = partial
        else:
            current = candidate
            committed.append(transaction["id"])
    out = workspace / "out"
    out.mkdir(exist_ok=True)
    with (out / "versions.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["service", "version"])
        writer.writerows(sorted(current.items()))
    (out / "audit.json").write_text(json.dumps({"committed": committed, "rolled_back": rolled_back}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
