"""Independent fixed-instance water and startup-cost validation."""
import csv
import json
from pathlib import Path
import re
import sys

TASK = Path(__file__).resolve().parents[1]
# Independently checked via state DP in the source candidate's audit, plus direct balances.
# Electricity 9+5+0+6+12+3=35, two startups add 4.
OPTIMAL_PUMPS = [3, 5, 0, 3, 3, 3]
OPTIMAL_COST = 39


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key] = value
    return result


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
    checks = []
    def check(key, passed, detail):
        checks.append({'id': key, 'passed': bool(passed), 'detail': detail})
    check('inputs_preserved', input_files(workspace / 'inputs') == input_files(TASK / 'inputs'),
          '公开输入的文件集合和字节保持不变')
    rows, summary, schema = [], None, False
    try:
        with (workspace / 'out/schedule.csv').open(encoding='utf-8-sig', newline='') as handle:
            reader = csv.DictReader(handle, strict=True)
            text_rows = list(reader)
            schema = (reader.fieldnames is not None and len(reader.fieldnames) == 3 and
                      set(reader.fieldnames) == {'slot', 'pump', 'end_level'} and len(text_rows) == len(data['demand']))
            for row in text_rows:
                if set(row) != {'slot', 'pump', 'end_level'} or not all(isinstance(x, str) and re.fullmatch(r'[+-]?\d+', x.strip()) for x in row.values()):
                    schema = False
                    break
                rows.append({key: int(value) for key, value in row.items()})
        summary = read_json(workspace / 'out/summary.json')
    except (OSError, ValueError, csv.Error):
        schema = False
    schema = (schema and len(rows) == len(data['demand']) and {row['slot'] for row in rows} == set(range(1,len(data['demand'])+1)) and
              isinstance(summary, dict) and set(summary) == {'total_cost'} and type(summary['total_cost']) is int)
    check('output_contract', schema, '每时段一行、列名和整数值正确；汇总为严格整数JSON')
    feasible, levels_match, cost, pumps = False, False, None, []
    if schema:
        rows.sort(key=lambda row: row['slot'])
        level, previous, cost = policy['initial'], 0, 0
        feasible, levels_match = True, True
        for row, demand, price in zip(rows, data['demand'], data['price']):
            pump = row['pump']
            pumps.append(pump)
            feasible = feasible and pump in policy['pump_choices'] and level + pump <= policy['capacity']
            level += pump - demand
            feasible = feasible and level >= policy['min_end']
            levels_match = levels_match and row['end_level'] == level
            cost += pump * price + (policy['startup_cost'] if previous == 0 and pump > 0 else 0)
            previous = pump
        feasible = feasible and level >= policy['terminal_min']
    check('water_constraints', schema and feasible and levels_match,
          '允许抽水量、抽水后峰值容量、逐段末水位、期末储备及所报水位均正确')
    check('startup_accounting', schema and summary['total_cost'] == cost,
          '费用包括每段电费及每次0到正抽水的启动费用')
    check('optimal_plan', schema and feasible and pumps == OPTIMAL_PUMPS and cost == OPTIMAL_COST,
          '达到固定实例最低费用、最少总水量及字典序平局目标')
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
