import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference import solve


if __name__ == "__main__":
    solve(Path(sys.argv[1]), backfill_mode="negative")
