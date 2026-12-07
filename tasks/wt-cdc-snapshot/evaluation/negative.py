import sys
from pathlib import Path
from reference import solve


if __name__ == "__main__":
    solve(Path(sys.argv[1]), allow_stale_resurrection=True)
