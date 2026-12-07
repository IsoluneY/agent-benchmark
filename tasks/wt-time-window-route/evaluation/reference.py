"""Enumerate routes, construct one valid earliest-service timetable."""
import itertools
import json
from pathlib import Path
import sys


def solve(workspace):
    data = json.loads((workspace / 'inputs/data.json').read_text(encoding='utf-8'))
    policy = json.loads((workspace / 'inputs/policy.json').read_text(encoding='utf-8'))
    nodes = data['nodes']
    best = None
    for middle in itertools.permutations(sorted(data['stops'])):
        if any(middle.index(a) > middle.index(b) for a, b in policy['require_before']):
            continue
        clock, distance, previous = policy['start_time'], 0, policy['depot']
        starts = []
        for key in middle:
            travel = data['travel'][nodes.index(previous)][nodes.index(key)]
            distance += travel
            clock = max(clock + travel, data['stops'][key]['open'])
            if clock > data['stops'][key]['close']:
                break
            starts.append(clock)
            clock += data['stops'][key]['service']
            previous = key
        else:
            travel = data['travel'][nodes.index(previous)][nodes.index(policy['depot'])]
            distance += travel
            clock += travel
            route = [policy['depot'], *middle, policy['depot']]
            if clock <= policy['return_deadline'] and (best is None or (distance, route) < best[0]):
                best = ((distance, route), starts, clock)
    if best is None:
        raise ValueError('No feasible route')
    return {'route': best[0][1], 'service_starts': best[1], 'return_time': best[2], 'distance': best[0][0]}


def main(workspace):
    (workspace / 'out').mkdir(exist_ok=True)
    (workspace / 'out/route.json').write_text(json.dumps(solve(workspace), indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
