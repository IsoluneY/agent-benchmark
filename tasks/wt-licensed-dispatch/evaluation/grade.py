"""Independent fixed-instance acceptance; never imports or executes a submitted program."""
import csv
import json
from pathlib import Path
import sys

TASK = Path(__file__).resolve().parents[1]
# Separate AI-assisted arithmetic check: J1 needs electrical+high, so only A can do it (19).
# J2 then needs C (24), and cheapest J3 is D (8): unique optimum 51.
OPTIMAL_IDS = ('A', 'C', 'D')
OPTIMAL_COST = 51


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate JSON key')
        obj[key] = value
    return obj


def read_json(file):
    return json.loads(file.read_text(encoding='utf-8-sig'), object_pairs_hook=unique_object,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite JSON')))


def input_files(directory):
    if not directory.is_dir() or directory.is_symlink() or directory.is_junction():
        return None
    files = {}
    for path in directory.rglob('*'):
        if path.is_symlink() or path.is_junction():
            return None
        if path.is_file():
            files[path.relative_to(directory).as_posix()] = path.read_bytes()
    return files


def grade(workspace):
    data, policy = [read_json(TASK / 'inputs' / name) for name in ['data.json', 'policy.json']]
    jobs = {row['id']: row for row in data['jobs']}
    workers = {row['id']: row for row in data['workers']}
    checks = []
    def check(key, passed, detail):
        checks.append({'id': key, 'passed': bool(passed), 'detail': detail})
    check('inputs_preserved', input_files(workspace / 'inputs') == input_files(TASK / 'inputs'),
          '公开输入的文件集合和字节保持不变')
    rows, summary, schema = [], None, False
    try:
        with (workspace / 'out/dispatch.csv').open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.DictReader(handle, strict=True)
            rows = list(reader)
            schema = (reader.fieldnames is not None and len(reader.fieldnames) == 2 and
                      set(reader.fieldnames) == {'job', 'worker'} and
                      all(set(row) == {'job', 'worker'} and all(isinstance(v, str) for v in row.values()) for row in rows))
        summary = read_json(workspace / 'out/summary.json')
    except (OSError, ValueError, csv.Error):
        schema = False
    schema = (schema and isinstance(summary, dict) and set(summary) == {'total_cost'} and
              type(summary['total_cost']) is int)
    check('output_contract', schema, '派单CSV列与汇总JSON字段、整数类型正确')
    identifiers = (schema and len(rows) == len(jobs) and
                   {row['job'] for row in rows} == set(jobs) and
                   all(row['worker'] in workers for row in rows))
    eligible = False
    cost = None
    selected = {}
    if identifiers:
        selected = {row['job']: row['worker'] for row in rows}
        eligible = (all(list(selected.values()).count(key) <= policy['max_jobs_per_worker'] for key in workers) and
                    all(job['skill'] in workers[selected[key]]['skills'] and
                        (job['license'] is None or job['license'] in workers[selected[key]]['licenses'])
                        for key, job in jobs.items()))
        cost = sum(workers[selected[key]]['cost'] * job['hours'] + policy['travel_cost'][selected[key]][key]
                   for key, job in jobs.items())
    check('licensed_assignment', identifiers and eligible, '每项工作恰好一次、人员不超限、技能和执照同时满足')
    check('cost_consistency', schema and cost is not None and summary['total_cost'] == cost,
          '汇总与实际人工费及交通费一致')
    check('optimal_plan', eligible and cost == OPTIMAL_COST and tuple(selected[key] for key in sorted(jobs)) == OPTIMAL_IDS,
          '达到固定实例最低总成本并遵循公开平局规则')
    return checks


if __name__ == '__main__':
    try:
        checks = grade(Path(sys.argv[1]))
        passed = all(row['passed'] for row in checks)
        print(json.dumps({'passed': passed, 'checks': checks}, ensure_ascii=True))
        sys.exit(0 if passed else 1)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('评分工程错误：' + str(error), file=sys.stderr)
        sys.exit(2)
