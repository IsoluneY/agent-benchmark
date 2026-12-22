"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    from fractions import Fraction
    from functools import lru_cache
    policy=inputs["notice.json"]
    optimization=inputs["visits.json"]
    views={}
    ranking={}
    for label,known in policy["knowledge"].items():
        latest={}
        for source,revision,seen,value in inputs["assays.json"]:
            if seen<=known and (source not in latest or latest[source][0]<revision):
                latest[source]=(revision,value)
        versions={}
        for batch,revision,seen,parts in inputs["formulas.json"]:
            if seen<=known and (batch not in versions or versions[batch][0]<revision):
                versions[batch]=(revision,parts)
        filters={}
        for batch,rev,seen,weights in inputs["treatments.json"]:
            if seen<=known and (batch not in filters or filters[batch][0]<rev):
                filters[batch]=(rev,weights)
        @lru_cache(maxsize=None)
        def components(batch):
            if batch in versions:
                parts=versions[batch][1]
                mass=sum(parts.values())
                signals={}
                for part,amount in parts.items():
                    for source,risk in components(part).items():
                        signals[source]=signals.get(source,Fraction(0))+risk*amount/mass
            else:
                val=latest.get(batch,(0,0))[1]
                signals={batch:Fraction(val,10000)} if val else {}
            multipliers=filters.get(batch,(0,{}))[1]
            return {src:risk*Fraction(multipliers.get(src,10000),10000) for src,risk in signals.items()
                    if risk>0 and multipliers.get(src,10000)>0}
        net={}
        for day,seq,seen,op,shipment,site,lines in sorted(inputs["flow.json"]):
            if day>policy["stock_day"] or seen>known:
                continue
            if op=="ship":
                net[shipment]=site,dict(lines)
            elif shipment in net:
                for batch,units in lines.items():
                    net[shipment][1][batch]-=units
        mix={batch:components(batch) for batch in policy["tracked_lots"]}
        fractions={batch:{src:[r.numerator,r.denominator] for src,r in origin.items()} for batch,origin in mix.items()}
        notices={}
        visits={}
        for shipment,(site,lines) in sorted(net.items()):
            quantity=0
            score=Fraction(0)
            for lot,units in sorted(lines.items()):
                total=sum(mix[lot].values())
                if units>0 and total*10000>=policy["site_threshold_bp"][site]:
                    notices.setdefault(site,{})[shipment+"/"+lot]=units
                    quantity+=units
                    score+=total*units*optimization["site_weight"][site]
            if quantity:
                visits[shipment]=(site,quantity,score,optimization["minutes"][shipment])
        views[label]={"formula_revisions":{batch:r[0] for batch,r in versions.items()},
                      "source_mix":fractions,"site_notices":notices}
        ranking[label]=visits
    visits=ranking["final"]
    sites=sorted(optimization["site_caps"])
    from itertools import combinations
    causes={}
    for site,lines in views["final"]["site_notices"].items():
        need=policy["site_threshold_bp"][site]
        by_line={}
        for line in lines:
            _,batch=line.split("/")
            parts={source:Fraction(*value) for source,value in views["final"]["source_mix"][batch].items()}
            minimal=[]
            for n in range(1,len(parts)+1):
                for subset in combinations(sorted(parts),n):
                    if sum(parts[s] for s in subset)*10000>=need and not any(set(old)<set(subset) for old in minimal):
                        minimal.append(list(subset))
            by_line[line]=sorted(minimal)
        causes[site]=by_line
    coverage=[]
    names=sorted(visits)
    for front in range(1<<len(names)):
        allotted=0
        quantity=0
        score=Fraction(0)
        counts=dict.fromkeys(sites,0)
        selected=[]
        for index,shipment in enumerate(names):
            if front>>index&1:
                site,units,risk,time=visits[shipment]
                allotted+=time
                counts[site]+=1
                quantity+=units
                score+=risk
                selected.append(shipment)
        if allotted<=optimization["total_minutes"] and all(counts[s]<=optimization["site_caps"][s] for s in sites):
            coverage.append((-score,-quantity,allotted,selected))
    risk,quantity,minutes,selected=min(coverage)
    neg=-risk
    return {"preview":views["preview"],"final":views["final"],"trigger_sets":causes,
            "field_plan":{"shipments":selected,"minutes":minutes,"units":-quantity,
                          "weighted_signal":[neg.numerator,neg.denominator]}}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
