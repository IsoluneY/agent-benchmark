from pathlib import Path
import sys
from reference import solve

if __name__ == "__main__":
    solve(Path(sys.argv[1]), omit_player=True)
