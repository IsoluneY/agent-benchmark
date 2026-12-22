"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve_meter(inputs):
    rules = inputs["close.json"]
    chosen = {}
    for eid, revision, arrival, account, tick, units, state in inputs["meter.json"]:
        if arrival <= rules["posted_cutoff"] and (eid not in chosen or chosen[eid][0] < revision):
            chosen[eid] = revision, account, tick, units, state
    rates = inputs["plans.json"]
    customers = {}
    for eid, (revision, account, tick, units, state) in chosen.items():
        local = tick + rates[account]["offset"]
        if rules["range"][0] <= local < rules["range"][1]:
            customers.setdefault(account, []).append((local,eid,units,state))
    per_event = {}
    invoices = {}
    for account, entries in customers.items():
        config = rates[account]
        accumulated = {}
        subtotal = 0
        for local, eid, units, state in sorted(entries):
            bucket = local // 24
            used = accumulated.get(bucket,0)
            prefix = min(units,max(config["tier_units"] - used, 0)) if state == "active" else 0
            suffix = units - prefix if state == "active" else 0
            price = prefix * config["low_millicents"] + suffix * config["high_millicents"]
            if state == "active" and rules["peak"][0] <= local % 24 < rules["peak"][1]:
                price += units * config["peak_millicents"]
            accumulated[bucket] = used + prefix + suffix
            subtotal += price
            per_event[eid] = {"revision":chosen[eid][0],"local_day":bucket,"base_units":prefix,
                              "overflow_units":suffix,"charge_millicents":price}
        cents = (subtotal + 500) // 1000
        invoices[account] = {"subtotal_millicents":subtotal,"precredit_cents":cents,
                             "payable_cents":max(0,cents-config["credit_cents"])}
    return {"visible_revisions":{eid:row[0] for eid,row in chosen.items()},
            "event_charges": per_event,"invoices": invoices}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve_meter(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
