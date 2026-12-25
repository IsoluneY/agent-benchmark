import sys
from pathlib import Path

from reference import solve

# Obsolete B policy: winback merged into new, all trial_to_paid treated as new,
# and no group-level cancel/new offset. corrections.csv stays correct.
solve(Path(sys.argv[1]), obsolete_b_rules=True)
