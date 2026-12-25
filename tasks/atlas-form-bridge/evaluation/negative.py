"""Remove one probe from a branch that is reachable only after a misread."""
import csv
import sys
from pathlib import Path

from reference import solve, write

root = Path(sys.argv[1])
result = solve(root)
with (root / "inputs/probes.csv").open(encoding="utf-8") as stream:
    probes = {r["id"]: r for r in csv.DictReader(stream)}
with (root / "inputs/states.csv").open(encoding="utf-8") as stream:
    loads = {r["id"]: int(r["load_seconds"]) for r in csv.DictReader(stream)}
card = next(c for c in result["branches"] if c["seen"] == [0, 0])
card["tests"].pop()
used = [probes[k] for k in result["first"] + card["tests"]]
card["seconds"] = sum(int(r["seconds"]) for r in used) + sum(loads[s] for s in {r["start"] for r in used})
write(root, result)
