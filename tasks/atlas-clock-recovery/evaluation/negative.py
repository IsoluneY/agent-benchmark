"""Mistake overlapping phase-conditioned sets for disjoint categories."""
import sys
from pathlib import Path

from reference import solve, deliver


if __name__ == "__main__":
    root = Path(sys.argv[1])
    report = solve(root)
    row = report["phase_routes"]["12"]
    # Treat a compatible zero phase as exclusive and discard the others.
    assert row["0"] == report["route_count"] and len(row) > 1
    report["phase_routes"]["12"] = {"0": row["0"]}
    deliver(root, report)
