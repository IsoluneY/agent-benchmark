"""Compute a complete water/cost schedule by enumerating allowed pump choices."""
import csv
import itertools
import json
from pathlib import Path
import sys


def solve(workspace):
    data = json.loads((workspace / 'inputs/data.json').read_text(encoding='utf-8'))
    policy = json.loads((workspace / 'inputs/policy.json').read_text(encoding='utf-8'))
    best = None
    for pumps in itertools.product(policy['pump_choices'], repeat=len(data['demand'])):
        level, previous, cost, levels = policy['initial'], 0, 0, []
        for pump, demand, price in zip(pumps, data['demand'], data['price']):
            if level + pump > policy['capacity']:
                break
            level += pump - demand
            if level < policy['min_end']:
                break
            levels.append(level)
            cost += pump * price + (policy['startup_cost'] if previous == 0 and pump > 0 else 0)
            previous = pump
        else:
            key = (cost, sum(pumps), pumps)
            if level >= policy['terminal_min'] and (best is None or key < best[0]):
                best = (key, levels)
    if best is None:
        raise ValueError('No feasible pumping schedule')
    return list(best[0][2]), best[1], best[0][0]


def main(workspace):
    pumps, levels, cost = solve(workspace)
    (workspace / 'out').mkdir(exist_ok=True)
    with (workspace / 'out/schedule.csv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['slot', 'pump', 'end_level'])
        writer.writerows((index, pump, level) for index, (pump, level) in enumerate(zip(pumps, levels), 1))
    (workspace / 'out/summary.json').write_text(json.dumps({'total_cost': cost}) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
