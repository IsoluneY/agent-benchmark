"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve_trace(inputs):
    offsets = inputs["collector.json"]["clock_add_ms"]
    cutoff = inputs["collector.json"]["cutoff"]
    attempts = {}
    for name, rev, seen, host, start, end, status in inputs["attempts.json"]:
        if seen <= cutoff and (name not in attempts or attempts[name][0] < rev):
            attempts[name] = rev, host, start + offsets[host], end + offsets[host], status
    rows = {name: {"revision": rev, "start": start, "end": end, "status": status}
            for name, (rev, _, start, end, status) in attempts.items()}
    admitted = {}
    edges = {}
    for step, names in inputs["manifest.json"].items():
        admitted[step] = min((attempts[name][3], name) for name in names["attempts"]
                             if name in attempts and attempts[name][4] == "ok")[1]
        edges[step] = names["after"]
    durations = {step: rows[name]["end"] - rows[name]["start"] for step,name in admitted.items()}
    def best(step):
        prefixes = [best(parent) for parent in edges[step]] or [(0, [])]
        duration, path = min(prefixes, key=lambda item: (-item[0],item[1]))
        return duration + durations[step], [*path, step]
    total, path = best("publish")
    host_ms = {}
    for host in offsets:
        active = set()
        for _, name, start, end, _ in attempts.values():
            if host == name:
                active.update(range(start,end))
        host_ms[host] = len(active)
    return {"normalized_attempts": rows, "chosen_attempts": admitted,
            "critical_chain": {"steps": path,"work_ms":total}, "host_busy_ms":host_ms}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve_trace(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
