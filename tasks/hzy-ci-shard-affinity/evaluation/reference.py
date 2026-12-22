"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve_shards(inputs):
    from itertools import product
    env = inputs["workers.json"]
    tests = sorted(inputs["suites.json"])
    suites = inputs["suites.json"]
    workers = sorted(env["startups"])
    index = {name: number for number, name in enumerate(workers)}
    pair_positions = [(tests.index(a), tests.index(b)) for a,b in env["separate"]]
    objective = None
    for plan in product(*(tuple(index[w] for w in suites[t]["eligible"]) for t in tests)):
        if any(plan[a] == plan[b] for a,b in pair_positions):
            continue
        loads = [0] * len(workers)
        groups = [set() for _ in workers]
        for test, w in zip(tests, plan):
            suite = suites[test]
            loads[w] += suite["seconds"]
            group = suite["runtime"]
            if group not in groups[w]:
                groups[w].add(group)
                loads[w] += env["startups"][workers[w]][group]
        cost = max(loads), sum(loads), plan
        if objective is None or cost < objective:
            objective = cost
            best_loads = loads
    maximum, total, plan = objective
    return {
        "assignments": {test: workers[w] for test, w in zip(tests, plan)},
        "worker_seconds": dict(zip(workers, best_loads)),
        "objective": {"makespan": maximum, "total_seconds": total},
    }

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve_shards(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
