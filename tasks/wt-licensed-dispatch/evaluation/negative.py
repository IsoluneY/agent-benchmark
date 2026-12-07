"""A superficially cheaper assignment that forgets the required high-voltage license."""
import csv
import json
from pathlib import Path
import sys
from reference import main


def negative(workspace):
    main(workspace)
    with (workspace / 'out/dispatch.csv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerows([['job', 'worker'], ['J1', 'B'], ['J2', 'C'], ['J3', 'D']])
    # The incorrect plan is internally cost-consistent: 11 + 24 + 8 = 43.
    (workspace / 'out/summary.json').write_text(json.dumps({'total_cost': 43}) + '\n', encoding='utf-8')


if __name__ == '__main__':
    negative(Path(sys.argv[1]))
