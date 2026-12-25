import sys
from pathlib import Path

from reference import solve

# Keep corrections.csv and basis_cents correct, but apply the obsolete draft rebate rule:
# whole-amount progressive rate and a uniform 8,000,000-cent cap for every tier.
solve(Path(sys.argv[1]), obsolete_rebate=True)
