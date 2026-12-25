import sys
from pathlib import Path

from reference import solve


if __name__ == "__main__":
    # Near-miss: a valid partial reversal is validated, then incorrectly applied as a full reversal.
    # The complete replay and every aggregate are regenerated so the wrong bridge remains self-consistent.
    solve(Path(sys.argv[1]), partial_as_full=True)
