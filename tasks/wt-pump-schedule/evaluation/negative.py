"""A physically correct optimum schedule whose summary omits both startup fees."""
import json
from pathlib import Path
import sys
from reference import main


def negative(workspace):
    main(workspace)
    # Correct electricity fee 35 but omitted two startups of 2 each.
    (workspace / 'out/summary.json').write_text(json.dumps({'total_cost': 35}) + '\n', encoding='utf-8')


if __name__ == '__main__':
    negative(Path(sys.argv[1]))
