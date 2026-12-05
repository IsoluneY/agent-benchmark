import sys
from pathlib import Path

from reference import solve


# Keep the outputs mutually consistent while applying the obsolete west boundary.
solve(Path(sys.argv[1]), apply_west_revision=False)
