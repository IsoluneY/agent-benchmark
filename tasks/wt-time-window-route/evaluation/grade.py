"""Validate fixed-instance route optimality and all legal waiting schedules independently."""
import json
from pathlib import Path
import sys

TASK = Path(__file__).resolve().parents[1]
# Trusted fixed-instance optimum, separately enumerated and reviewed with AI assistance.
OPTIMAL_ROUTE = ['H', 'A', 'B', 'C', 'D', 'H']
OPTIMAL_DISTANCE = 13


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
    try:
        plan = read_json(workspace / 'out/route.json')
    except (OSError, ValueError):
        plan = None
    schema = (isinstance(plan, dict) and set(plan) == {'route', 'service_starts', 'return_time', 'distance'} and
              isinstance(plan['route'], list) and len(plan['route']) == 6 and
              all(type(x) is str for x in plan['route']) and
              isinstance(plan['service_starts'], list) and len(plan['service_starts']) == 4 and
              all(type(x) is int for x in plan['service_starts']) and
              type(plan['return_time']) is int and type(plan['distance']) is int)
    check('output_contract', schema, '结果字段、数组长度和严格整数类型符合合同')
    route_valid, distance, timed = False, None, False
    if schema:
        route = plan['route']
        middle = route[1:-1]
        route_valid = (route[0] == route[-1] == policy['depot'] and
                       set(middle) == set(data['stops']) and len(set(middle)) == 4 and
                       all(middle.index(a) < middle.index(b) for a, b in policy['require_before']))
        if route_valid:
            nodes = data['nodes']
            distance = sum(data['travel'][nodes.index(a)][nodes.index(b)] for a, b in zip(route, route[1:]))
            previous, clock = policy['depot'], policy['start_time']
            timed = True
            for stop, start in zip(middle, plan['service_starts']):
                row = data['stops'][stop]
                arrival = clock + data['travel'][nodes.index(previous)][nodes.index(stop)]
                timed = timed and arrival <= start and row['open'] <= start <= row['close']
                clock = start + row['service']
                previous = stop
            returned = clock + data['travel'][nodes.index(previous)][nodes.index(policy['depot'])]
            timed = timed and plan['return_time'] == returned <= policy['return_deadline']
    check('route_optimality', route_valid and plan['route'] == OPTIMAL_ROUTE and distance == OPTIMAL_DISTANCE and plan['distance'] == distance,
          '完整路线满足访问与先后约束，距离正确且达到规范最优路线')
    check('time_feasibility', schema and route_valid and timed,
          '服务不早于实际到达且在窗口内，返回时刻与服务耗时一致且未超截止；接受合法等待')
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
