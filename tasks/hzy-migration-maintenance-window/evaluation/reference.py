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
    branch=limits["secondary_hour"]
    def enumerate_plans(scenario):
        crew=dict.fromkeys(hours,0)
        active={pool:dict.fromkeys(hours,0) for pool in limits["pool_limit"]}
        plans={}
        dates={}
        def place(index):
            if index == len(jobs):
                shared=tuple((name,dates[name][0]) for name in names if dates[name][0]<branch)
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
    families={}
    for family,(first,second) in limits["families"].items():
        by_root={}
        for common in plans[first].keys() & plans[second].keys():
            root=tuple((name,t) for name,t in common if t<reveal)
            by_root.setdefault(root,[]).append((common,{first:plans[first][common],second:plans[second][common]}))
        families[family]=by_root
    earliest=max(min(max(min(options) for options in pair.values())
                     for rows in family.values() for _,pair in rows) for family in families.values())
    best=None
    for cap in range(earliest,limits["end"]+1):
        for root in set.intersection(*(set(f) for f in families.values())):
            chosen={}
            mid={}
            total=0
            for family,groups in families.items():
                best_pair=None
                for common,pair in groups[root]:
                    if any(min(options)>cap for options in pair.values()):
                        continue
                    local={name:min((e for finish,e in opts.items() if finish<=cap),key=lambda e:e[0])
                           for name,opts in pair.items()}
                    cost=sum(limits["scenarios"][name]["weight"]*e[0][0] for name,e in local.items())
                    rank=(cost,tuple(local[name][0][1] for name in sorted(local)))
                    if best_pair is None or rank<best_pair[0]:
                        best_pair=rank,common,local
                if best_pair is None:
                    break
                rank,common,local=best_pair
                total+=rank[0]
                mid[family]=dict(common)
                chosen.update(local)
            if len(chosen)!=len(plans):
                continue
            rank=total,tuple(chosen[case][0][1] for case in sorted(chosen))
            if best is None or rank<best[0]:
                best=rank,root,mid,chosen
        if best is not None:
            break
    rank,shared,mid,chosen=best
    return {
        "before_decision":dict(shared),
        "before_secondary":mid,
        "schedules":{case:{name:{"start":s,"end":e} for name,(s,e) in schedule.items()}
                     for case,(_,schedule,_) in chosen.items()},
        "crew_by_hour":{case:{str(h):n for h,n in crew.items()}
                        for case,(_,_,crew) in chosen.items()},
        "objective":{"worst_finish":cap,"weighted_completion_sum":rank[0]},
    }

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
