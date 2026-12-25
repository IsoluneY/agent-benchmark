import sys
from pathlib import Path
from reference import solve

solve(Path(sys.argv[1]), early_filter=True)
