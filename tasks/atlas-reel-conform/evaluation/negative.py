"""Keep the best original plan but copy its price into one costlier reduced-capacity case."""
from pathlib import Path
import sys

from reference import solve, write

root = Path(sys.argv[1])
data = solve(root)
cache = data["cache"]
index = next(i for i, x in enumerate(cache["reduced"]) if x is not None and x > cache["cost"])
cache["reduced"][index] = cache["cost"]
write(root, data)
