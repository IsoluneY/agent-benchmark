import sys
from pathlib import Path

from reference import solve


if __name__ == "__main__":
    # Near-miss: use rounded arithmetic mean offsets instead of the required lower medians.
    # Every downstream artifact is regenerated consistently, including the postmortem report.
    solve(Path(sys.argv[1]), offset_mode="mean")
