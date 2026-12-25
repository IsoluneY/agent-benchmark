import sys
from pathlib import Path

from reference import default_rules, solve

# A self-consistent near miss: the wrong uniform 1,000,000-cent cap for B is
# encoded in the DSL and is also used to generate every public artifact.
rules = default_rules()
for item in rules["caps"]:
    if item["tier"] == "B":
        item["cap_cents"] = 1000000
solve(Path(sys.argv[1]), dsl_override=rules)
