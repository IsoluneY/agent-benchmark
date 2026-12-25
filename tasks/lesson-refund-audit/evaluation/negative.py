import sys
from pathlib import Path

from reference import solve

# Obsolete B leave rule: sick leave is NOT exempted from temporary-leave deduction.
# corrections.csv and summary are produced by the same pipeline (summary reflects changed refunds).
solve(Path(sys.argv[1]), wrong_sick_exemption=True)
