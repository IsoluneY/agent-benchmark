"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    config=inputs["manifest.json"]
    stages=list(config["after"])
    names=sorted(stages)
    reports={}
    for scenario in inputs["views.json"]:
        visible={}
        for row in inputs["attempts.json"]:
            if row["seen"]<=scenario["known"] and (row["id"] not in visible or row["rev"]>visible[row["id"]]["rev"]):
                key=row["clock"]
                offset=config["clock_add"][key]
                visible[row["id"]]=dict(row,start=row["start"]+offset,finish=row["finish"]+offset,
                                        announced=row["announced"]+offset)
        groups={stage:[] for stage in stages}
        for row in visible.values():
            if row["state"]=="ok" and row["host"] not in scenario["down"]:
                groups[row["step"]].append(row)
        selected={}
        occupied={}
        result=None
        options={}
        winners=0
        def explore(n,work,risk):
            nonlocal result,options,winners
            if n==len(stages):
                objective=(max(selected[s]["finish"] for s in config["sinks"]),risk,work)
                candidate=tuple(selected[name]["id"] for name in names)
                key=(*objective,candidate)
                if result is None or objective<result[:3]:
                    result=key
                    options={name:{a["id"]} for name,a in selected.items()}
                    winners=1
                elif objective==result[:3]:
                    result=min(result,key)
                    winners+=1
                    for name,a in selected.items():
                        options[name].add(a["id"])
                return
            stage=stages[n]
            for a in groups[stage]:
                if stage in config["sinks"] and result and a["finish"]>result[0]:
                    continue
                if any(not (selected[p]["output"]==a["reads"][p] and
                            selected[p]["announced"]+config["cross_delay"][selected[p]["host"]][a["host"]]<=a["start"])
                       for p in config["after"][stage]):
                    continue
                busy=occupied.setdefault(a["lane"],[])
                if any(start<a["finish"] and a["start"]<end for start,end in busy):
                    continue
                selected[stage]=a
                busy.append((a["start"],a["finish"]))
                explore(n+1,work+a["finish"]-a["start"],risk+a["risk"])
                busy.pop()
                del selected[stage]
        explore(0,0,0)
        audit={name:sorted(x["id"] for x in values) for name,values in groups.items()}
        if result is None:
            reports[scenario["id"]]=dict(visible_candidates=audit,winner=None,cooptimal_count=0,cooptimal_attempts={})
        else:
            finish,risk,work,winner=result
            reports[scenario["id"]]=dict(visible_candidates=audit,
                winner={"finish":finish,"risk":risk,"work":work,"selected":dict(zip(names,winner))},
                cooptimal_count=winners,cooptimal_attempts={name:sorted(ids) for name,ids in options.items()})
    return {"normal":reports["normal"],"missing_host":reports["missing_host"],"corrected":reports["corrected"]}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
