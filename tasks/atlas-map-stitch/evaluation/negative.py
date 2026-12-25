"""Recalculate Q with every other scan locked to the chosen orientation."""
import json
import sys
from pathlib import Path

from reference import ORIENTATIONS, agrees, solve, write


if __name__ == "__main__":
    root = Path(sys.argv[1])
    report = solve(root)
    scans = json.loads((root / "inputs/scans.json").read_text("utf-8"))
    matches = json.loads((root / "inputs/matches.json").read_text("utf-8"))
    pins = {s["id"]: s["pin"] for s in scans}
    pose = report["poses"]
    local = max(sum(m["weight"] for m in matches if agrees(pins, {**pose, "Q": code}, m))
                for code in ORIENTATIONS if code != pose["Q"])
    report["margins"]["Q"] = report["weight"] - local
    write(root, report)
