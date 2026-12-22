"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    from itertools import product
    model=inputs["manifest.json"]
    names=list(model["after"])
    offsets=model["clock_add"]
    reports={}
    for cutoff in model["snapshots"]:
        latest={}
        for attempt in inputs["attempts.json"]:
            name=attempt["id"]
            if attempt["seen"]<=cutoff and (name not in latest or attempt["revision"]>latest[name]["revision"]):
                offset=offsets[attempt["host"]]
                latest[name]=dict(attempt,start=attempt["start"]+offset,finish=attempt["finish"]+offset)
        options={stage:sorted((x for x in latest.values() if x["stage"]==stage and x["status"]=="ok"),
                             key=lambda x:x["id"]) for stage in names}
        best=None
        for choices in product(*(options[name] for name in names)):
            chosen=dict(zip(names,choices))
            def compatible(stage):
                attempt=chosen[stage]
                return all(attempt["inputs"][up]==chosen[up]["output"] and
                           chosen[up]["finish"]+int(chosen[up]["host"]!=attempt["host"])*model["cross_host_delay"]
                           <= attempt["start"] for up in model["after"][stage])
            if not all(compatible(stage) for stage in names):
                continue
            elapsed=chosen["publish"]["finish"]
            work=sum(a["finish"]-a["start"] for a in choices)
            objective=elapsed,work,tuple(chosen[k]["id"] for k in sorted(names))
            if best is None or objective<best[0]:
                best=objective,chosen
        def best_chain(stage):
            attempt=chosen[stage]
            duration=attempt["finish"]-attempt["start"]
            paths=[]
            for parent in model["after"][stage]:
                cost,path=best_chain(parent)
                ready=attempt["start"]-chosen[parent]["finish"]
                paths.append((cost+ready+duration,[*path,stage]))
            return min(paths,key=lambda q:(-q[0],q[1])) if paths else (duration,[stage])
        if best is None:
            plan=None
        else:
            rank,chosen=best
            chain,steps=best_chain("publish")
            plan={"attempts":{key:x["id"] for key,x in chosen.items()},
                  "finish":rank[0],"work":rank[1],"chain":{"duration":chain,"stages":steps}}
        reports[str(cutoff)]=plan
    return {"plans":reports,
            "last_visible_revision":{key:value["revision"] for key,value in latest.items()},
            "last_accepted_intervals":{key:[value["start"],value["finish"]] for key,value in latest.items()
                                       if value["status"]=="ok"}}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
