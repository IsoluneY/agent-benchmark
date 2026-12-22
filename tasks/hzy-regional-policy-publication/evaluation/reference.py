"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve_publish(inputs):
    policy = inputs["release-policy.md"]
    precedence = {}
    for line in policy.splitlines():
        if line.startswith("| "):
            role, _, weight, _ = line.strip("|").split("|")
            role = role.strip()
            if role != "来源":
                precedence[role] = int(weight)
    limit = inputs["calendar.json"]["known_at"]
    clauses = inputs["clauses.json"]
    report = {}
    for region in inputs["calendar.json"]["regions"]:
        by_clause = {}
        for clause in inputs["calendar.json"]["clauses"]:
            periods = []
            for day in range(*inputs["calendar.json"]["days"]):
                candidates = [rule for rule in clauses if rule["clause"] == clause
                              and rule["region"] in ("*",region) and rule["recorded"] <= limit
                              and rule["since"] <= day < rule["until"]
                              and rule["status"] == "signed"]
                if candidates:
                    best = min(candidates,key=lambda r:(-precedence[r["role"]],r["region"]=="*",-r["recorded"],r["id"]))
                    value,source=best["text"],best["id"]
                else:
                    value,source=None,None
                if periods and (periods[-1]["text"],periods[-1]["source"])==(value,source):
                    periods[-1]["until"]=day+1
                else:
                    periods.append({"since":day,"until":day+1,"text":value,"source":source})
            by_clause[clause]=periods
        report[region]=by_clause
    sources = sorted({p["source"] for r in report.values() for periods in r.values() for p in periods if p["source"] is not None})
    coverage = {region:sum(p["until"]-p["since"] for periods in r.values() for p in periods if p["source"] is None)
                for region,r in report.items()}
    return {"publication":report,"sources":sources,"missing_clause_days":coverage}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve_publish(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
