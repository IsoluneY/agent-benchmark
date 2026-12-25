import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from reference import solve


def create_near_miss(workspace):
    solve(workspace, attribution_mode="first")


if __name__ == "__main__":
    create_near_miss(Path(sys.argv[1]))
