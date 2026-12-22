"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve_recall(inputs):
    cutoff = inputs["notice.json"]["cutoff"]
    roots_by_lot = {lot: {lot} for lot in inputs["notice.json"]["source_lots"]}
    shipments = {}
    for tick, seq, op, name, site, payload in sorted(inputs["flow.json"]):
        if tick > cutoff:
            break
        if op == "blend":
            roots = set().union(*(roots_by_lot.get(lot, set()) for lot in payload))
            if roots:
                roots_by_lot[name] = roots
        elif op == "ship":
            shipments[name] = (site, payload.copy())
        elif op == "return":
            for lot, number in payload.items():
                shipments[name][1][lot] -= number
    notices = {}
    balances = {}
    for shipment, (site, lines) in shipments.items():
        for lot, number in lines.items():
            if number > 0 and lot in roots_by_lot:
                notices.setdefault(site, {})[shipment + "/" + lot] = number
                balances[lot] = balances.get(lot, 0) + number
    return {"lineage": {lot: sorted(roots) for lot, roots in roots_by_lot.items()},
            "site_notices": notices, "outstanding_units": balances}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve_recall(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
