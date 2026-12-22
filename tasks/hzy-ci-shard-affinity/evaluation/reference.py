"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    from functools import lru_cache
    from itertools import product
    suites=inputs["suites.json"]
    config=inputs["workers.json"]
    names=sorted(suites)
    ids=sorted(config["crew"])
    live=tuple(config["base_workers"])
    allbits=(1<<len(names))-1
    blocked=[0]*len(names)
    for a,b in config["separate"]:
        i,j=names.index(a),names.index(b)
        blocked[i]|=1<<j
        blocked[j]|=1<<i
    indexes={w:[i for i,n in enumerate(names) if w in suites[n]["eligible"]] for w in ids}

    @lru_cache(maxsize=None)
    def measure(worker, mask, mode):
        bounds=config["crew"][worker]
        if not mask:
            return 0
        groups=set()
        cost=0
        for i in indexes[worker]:
            bit=1<<i
            if mask&bit:
                if blocked[i]&mask:
                    return None
                spec=suites[names[i]]
                groups.add(spec["runtime"])
                cost+=spec[mode]
                mask ^= bit
        if mask or sum(config["cache_units"][g] for g in groups)>bounds["capacity"]:
            return None
        return cost+sum(bounds["setup"][g][mode] for g in groups)

    options={}
    for w in live:
        masks=[0]
        for u in indexes[w]:
            attach=[]
            for mask in masks:
                proposed=mask|(1<<u)
                size=measure(w,proposed,"normal")
                if size is not None and size<=config["normal_limit"]:
                    attach.append(proposed)
            masks+=attach
        options[w]=set(masks)
    remaining={}
    covering=0
    for w in reversed(live):
        remaining[w]=covering
        for mask in options[w]:
            covering|=mask

    @lru_cache(maxsize=None)
    def displace(lost, base_masks, cap):
        base=dict(zip(live,base_masks))
        untouched={w:m for w,m in base.items() if w!=lost}
        pinned={w:untouched.get(w,0) for w in ids if w!=lost}
        impacted=[i for i,n in enumerate(names) if base[lost]&(1<<i)]
        candidates=[tuple(w for w in ids if w!=lost and i in indexes[w]) for i in impacted]
        best=None
        for assignment in product(*candidates):
            local=pinned.copy()
            for i,w in zip(impacted,assignment):
                local[w]|=1<<i
            all_times={}
            for w,mask in local.items():
                t=measure(w,mask,"recovery")
                if t is None or t>cap:
                    break
                all_times[w]=t
            else:
                costs=max(all_times.values()),sum(all_times.values()),assignment
                if best is None or costs<best[0]:
                    best=costs,local,all_times
        return best

    def names_of(masks):
        return {name:w for w,mask in masks.items() for i,name in enumerate(names) if mask&(1<<i)}

    best=None
    base={}
    def plan(index,unassigned):
        nonlocal best
        if index<len(live):
            w=live[index]
            mandatory=unassigned&~remaining[w]
            for mask in options[w]:
                if mask&unassigned==mask and mask&mandatory==mandatory:
                    base[w]=mask
                    plan(index+1,unassigned^mask)
            return
        if unassigned:
            return
        times={w:measure(w,mask,"normal") for w,mask in base.items()}
        names_map=names_of(base)
        changes=sum(suites[name]["current"]!=w for name,w in names_map.items())
        base_masks=tuple(base[w] for w in live)
        best_bound=best[0][0] if best else config["recovery_upper"]
        recovery={}
        for failed in config["test_outages"]:
            pick=displace(failed,base_masks,best_bound)
            if pick is None:
                return
            recovery[failed]=pick
        worst=max(pick[0][0] for pick in recovery.values())
        scenario_sum=sum(pick[0][0]*config["test_outages"][failed] for failed,pick in recovery.items())
        rank=(worst,scenario_sum,max(times.values()),changes,tuple(names_map[n] for n in names))
        if best is None or rank<best[0]:
            best=rank,names_map,times,recovery
    plan(0,allbits)
    rank,normal,times,recovery=best
    return {"normal":{"assignments":normal,"seconds":times},
            "recovery":{failed:{"assignments":names_of(masks),"seconds":times}
                        for failed,(_,masks,times) in recovery.items()},
            "objective":{"worst_recovery":rank[0],"weighted_recovery_sum":rank[1],
                         "base_makespan":rank[2],"moved":rank[3]}}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
