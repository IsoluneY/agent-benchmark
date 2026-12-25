"""An equal-time substitution that works only with complete readouts."""
import csv
import sys
from pathlib import Path

from reference import EVENTS, solve, write

root = Path(sys.argv[1])
data = solve(root)
pos = data["tests"].index("P09")
data["tests"][pos] = "P02"
with (root / "inputs/probes.csv").open(encoding="utf-8") as f:
    probe = next(row for row in csv.DictReader(f) if row["id"] == "P02")
with (root / "inputs/states.csv").open(encoding="utf-8") as f:
    labels = [int(row["lamp"]) for row in csv.DictReader(f)]
for table in data["tables"]:
    state = int(probe["start"])
    for event in probe["keys"]:
        state = table["next"][state][EVENTS.index(event)]
    table["lamps"][pos] = labels[state]
write(root, data)
