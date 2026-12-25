"""Drop one probe only when the first batch already has a missing lamp."""
import csv
import sys
from pathlib import Path

from reference import solve, write

root = Path(sys.argv[1])
data = solve(root)
with (root / "inputs/probes.csv").open(encoding="utf-8") as f:
    probes = {r["id"]: r for r in csv.DictReader(f)}
with (root / "inputs/states.csv").open(encoding="utf-8") as f:
    loads = {r["id"]: int(r["load_seconds"]) for r in csv.DictReader(f)}
card = next(branch for branch in data["branches"] if None in branch["seen"])
card["tests"].pop()
scripts = data["first"] + card["tests"]
card["seconds"] = (sum(int(probes[s]["seconds"]) for s in scripts)
                   + sum(loads[k] for k in {probes[s]["start"] for s in scripts}))
write(root, data)
