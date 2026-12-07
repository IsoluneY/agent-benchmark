import sys
from pathlib import Path
from reference import solve


# Keep transfers atomic and audit the duplicate, but wrongly apply its amount again.
if __name__ == "__main__":
    solve(Path(sys.argv[1]), ignore_duplicates=False)
