import sys
from pathlib import Path

from reference import default_rules, solve

# Self-consistent wrong 20-minute gap: both the DSL and every public artifact
# come from the same evaluator, while the partition and hidden variants fail.
rules = default_rules()
rules["gap_seconds"] = 1200
solve(Path(sys.argv[1]), dsl_override=rules)
