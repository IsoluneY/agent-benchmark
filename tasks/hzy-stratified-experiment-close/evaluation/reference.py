"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve_experiment(inputs):
    from fractions import Fraction
    policy = inputs["experiment.json"]
    users = inputs["accounts.json"]
    exposure = {}
    excluded = {}
    for user, stratum in users.items():
        events = sorted((tick, arm, eid) for eid, account, tick, arm in inputs["exposures.json"]
                        if user == account and policy["enrollment"][0] <= tick < policy["enrollment"][1])
        arms = {arm for _,arm,_ in events}
        if not events:
            excluded[user] = "not_enrolled"
        elif len(arms) > 1:
            excluded[user] = "crossover"
        else:
            tick, arm, eid = events[0]
            exposure[user] = {"event":eid,"arm":arm,"stratum":stratum,"tick":tick}
    orders = {}
    for order, user, time, seen, revision, cents in inputs["orders.json"]:
        if seen <= policy["close_seen"] and (order not in orders or orders[order][0] < revision):
            orders[order] = revision,user,time,cents
    credits = {}
    for user, info in exposure.items():
        credits[user] = {"net_cents":0,"orders":[]}
        start = info["tick"]
        for order, (_, account, placed, amount) in sorted(orders.items()):
            if user == account and start <= placed < start + policy["followup_ticks"] and amount > 0:
                credits[user]["net_cents"] += amount
                credits[user]["orders"].append(order)
    summary = {stratum:{"A":{"n":0,"converted":0,"net_cents":0},
                        "B":{"n":0,"converted":0,"net_cents":0}}
               for stratum in policy["weights"]}
    for user, info in exposure.items():
        stats = summary[info["stratum"]][info["arm"]]
        stats["n"] += 1
        stats["converted"] += bool(credits[user]["orders"])
        stats["net_cents"] += credits[user]["net_cents"]
    lift = Fraction(0)
    for stratum, members in summary.items():
        a,b = members["A"],members["B"]
        lift += Fraction(policy["weights"][stratum],sum(policy["weights"].values())) * (
            Fraction(b["converted"],b["n"]) - Fraction(a["converted"],a["n"]))
    return {"enrolled":exposure,"excluded":excluded,"attribution":credits,"strata":summary,
            "adjusted_lift":{"numerator":lift.numerator,"denominator":lift.denominator}}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve_experiment(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
