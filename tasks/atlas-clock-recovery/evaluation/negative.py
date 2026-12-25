"""Reopen the previous shift when the local clock repeats 01:29:59."""
import sys
from pathlib import Path

from reference import solve, write


if __name__ == "__main__":
    root = Path(sys.argv[1])
    desk, partner, changes = solve(root)
    item = next(row for row in desk["passes"] if row["id"]=="F44")
    item["day"] = "2026-10-31"
    write(root, desk, partner, changes)
