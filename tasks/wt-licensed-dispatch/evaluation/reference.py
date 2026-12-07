"""Compute the minimum-cost assignment from the public materials."""
import csv
import itertools
import json
from pathlib import Path
import sys


def solve(workspace):
    data = json.loads((workspace / 'inputs/data.json').read_text(encoding='utf-8'))
    policy = json.loads((workspace / 'inputs/policy.json').read_text(encoding='utf-8'))
    jobs = sorted(data['jobs'], key=lambda row: row['id'])
    workers = {row['id']: row for row in data['workers']}
    best = None
    for ids in itertools.product(sorted(workers), repeat=len(jobs)):
        if any(ids.count(key) > policy['max_jobs_per_worker'] for key in set(ids)):
            continue
        if any(job['skill'] not in workers[key]['skills'] or
               (job['license'] is not None and job['license'] not in workers[key]['licenses'])
               for job, key in zip(jobs, ids)):
            continue
        cost = sum(workers[key]['cost'] * job['hours'] + policy['travel_cost'][key][job['id']]
                   for job, key in zip(jobs, ids))
        if best is None or (cost, ids) < best:
            best = (cost, ids)
    if best is None:
        raise ValueError('No feasible assignment')
    return [(job['id'], key) for job, key in zip(jobs, best[1])], best[0]


def main(workspace):
    rows, total = solve(workspace)
    (workspace / 'out').mkdir(exist_ok=True)
    with (workspace / 'out/dispatch.csv').open('w', encoding='utf-8', newline='') as handle:
        writer = csv.writer(handle)
        writer.writerow(['job', 'worker'])
        writer.writerows(rows)
    (workspace / 'out/summary.json').write_text(json.dumps({'total_cost': total}) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
