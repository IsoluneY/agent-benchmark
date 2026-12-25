"""Keep per-photo totals, but mistake a neighbouring job for the actual one."""
import sys
from pathlib import Path

from reference import solve, deliver


if __name__ == "__main__":
    root = Path(sys.argv[1])
    report = solve(root)
    row = report["reads"]["L001"]
    row["jobs"]["J001"] += row["jobs"].pop("J002")
    deliver(root, report)
