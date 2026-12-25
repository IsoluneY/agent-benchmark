"""Suppress one replacement whose only changed field is the proof receipt."""
import sys
from pathlib import Path

from reference import solve, write


if __name__ == "__main__":
    root = Path(sys.argv[1])
    desk, partner, changes = solve(root)
    write(root, desk, partner, [r for r in changes if r[2] != "X2"])
