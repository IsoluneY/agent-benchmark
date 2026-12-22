"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    jobs=inputs["jobs.json"]
    limits=inputs["windows.json"]
    hours=range(limits["start"],limits["end"])
    names=sorted(job["id"] for job in jobs)
    reveal=limits["decision_hour"]
    def enumerate_plans(scenario):
        crew=dict.fromkeys(hours,0)
        active={pool:dict.fromkeys(hours,0) for pool in limits["pool_limit"]}
        plans={}
        dates={}
        def place(index):
            if index == len(jobs):
                shared=tuple((name,dates[name][0]) for name in names if dates[name][0]<reveal)
                finish=max(e for _,e in dates.values())
                cost=sum(j["weight"]*dates[j["id"]][1] for j in jobs)
                rank=(cost,tuple(dates[name][0] for name in names))
                group=plans.setdefault(shared,{})
                if finish not in group or rank < group[finish][0]:
                    group[finish]=rank,dates.copy(),crew.copy()
                return
            job=jobs[index]
            name,pool,n=job["id"],job["pool"],job["crew"]
            earliest=max([job["earliest"],*(dates[p][1] for p in job["after"])])
            for start in range(earliest,job["deadline"]-job["hours"]+1):
                end=start+job["hours"]
                span=range(start,end)
                if any(slot in scenario["freeze"][pool]
                       or crew[slot]+n>scenario["crew"][slot-limits["start"]]
                       or active[pool][slot]>=limits["pool_limit"][pool] for slot in span):
                    continue
                dates[name]=(start,end)
                for slot in span:
                    crew[slot]+=n
                    active[pool][slot]+=1
                place(index+1)
                for slot in span:
                    crew[slot]-=n
                    active[pool][slot]-=1
                del dates[name]
        place(0)
        return plans
    plans={name:enumerate_plans(scenario) for name,scenario in limits["scenarios"].items()}
    best=None
    for shared in plans["normal"].keys() & plans["reduced"].keys():
        plans_pair={case:variants[shared] for case,variants in plans.items()}
        worst=max(min(variants) for variants in plans_pair.values())
        chosen={case:min((entry for end,entry in options.items() if end<=worst),key=lambda x:x[0])
                for case,options in plans_pair.items()}
        cost=sum(entry[0][0] for entry in chosen.values())
        rank=worst,cost,chosen["normal"][0][1],chosen["reduced"][0][1]
        if best is None or rank<best[0]:
            best=rank,shared,chosen
    rank,shared,chosen=best
    return {
        "before_decision":dict(shared),
        "schedules":{case:{name:{"start":s,"end":e} for name,(s,e) in schedule.items()}
                     for case,(_,schedule,_) in chosen.items()},
        "crew_by_hour":{case:{str(h):n for h,n in crew.items()}
                        for case,(_,_,crew) in chosen.items()},
        "objective":{"worst_finish":rank[0],"weighted_completion_sum":rank[1]},
    }

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
