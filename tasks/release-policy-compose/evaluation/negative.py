import sys
from pathlib import Path

from reference import solve


if __name__ == "__main__":
    solve(Path(sys.argv[1]), test_results_mode="vip_unconditional")
