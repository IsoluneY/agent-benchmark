"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    from fractions import Fraction
    settings = inputs["notice.json"]
    movements = inputs["flow.json"]
    tests = {}
    for lot, revision, received, units in inputs["assays.json"]:
        if received <= settings["known_at"] and (lot not in tests or revision > tests[lot][0]):
            tests[lot] = revision,units
    mixes={}
    for lot,revision,received,components in inputs["formulas.json"]:
        if received <= settings["known_at"] and (lot not in mixes or revision > mixes[lot][0]):
            mixes[lot]=revision,components
    def shares(lot):
        if lot not in mixes:
            amount=Fraction(tests.get(lot,(0,0))[1],10000)
            return {lot:amount} if amount else {}
        parts=mixes[lot][1]
        denominator=sum(parts.values())
        result={}
        for component, mass in parts.items():
            for source, value in shares(component).items():
                result[source]=result.get(source,Fraction(0))+mass*value/denominator
        return result

    lots={lot:shares(lot) for lot in settings["tracked_lots"]}
    qualified={}
    net={}
    for day,sequence,recorded,op,shipment,site,lines in sorted(movements):
        if day > settings["stock_day"] or recorded > settings["known_at"]:
            continue
        if op == "ship":
            net[shipment] = site, dict(lines)
        elif shipment in net:
            for lot,quantity in lines.items():
                net[shipment][1][lot] -= quantity
    for loc, lines in net.values():
        qualified.setdefault(loc,{})
    candidates={}
    for shipment,(site,lines) in net.items():
        threshold=settings["site_threshold_bp"][site]
        for lot,units in lines.items():
            if units > 0 and sum(lots[lot].values())*10000 >= threshold:
                qualified[site][shipment+"/"+lot]=units
                candidates[lot]=candidates.get(lot,0)+units
    def fraction(number):
        return [number.numerator,number.denominator]
    return {"formula_revisions":{lot:rev for lot,(rev,_) in mixes.items()},
            "source_mix":{lot:{source:fraction(value) for source,value in values.items()}
                          for lot,values in lots.items()},
            "site_notices":{loc:lines for loc,lines in qualified.items() if lines},
            "outstanding_units":candidates}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
