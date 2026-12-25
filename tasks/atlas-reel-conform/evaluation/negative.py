"""Lose the residual transparency when conforming a nested shot."""
import sys
from fractions import Fraction
from pathlib import Path

from reference import solve, write

root = Path(sys.argv[1])
data = solve(root)
for frame in data["mix"]:
    total = sum(Fraction(n, d) for _, _, n, d in frame)
    if len(frame) >= 2 and 0 < total < 1:
        for row in frame:
            value = Fraction(*row[2:]) / total
            row[2:] = [value.numerator, value.denominator]
        break
else:
    raise RuntimeError("no partially transparent overlap")
write(root, data)
