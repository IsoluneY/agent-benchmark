"""One indistinguishable world takes an equally costly, different U-turn."""
import sys
from pathlib import Path

from reference import solve, write


if __name__ == "__main__":
    root = Path(sys.argv[1])
    report = solve(root)
    paths = report["frontier"][0]["actions"]
    # At the first upper reader two worlds received the same bit. Their
    # U-turns must agree even though LL and RR lead to identical geometry.
    i = next(k for k, path in enumerate(paths) if path.startswith("LFFFFFFXRR"))
    paths[i] = paths[i].replace("RR", "LL", 1)
    write(root, report)
