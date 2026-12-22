"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve(inputs):
    from functools import lru_cache

    specs = inputs["suites.json"]
    fleet = inputs["workers.json"]
    worker_ids = sorted(fleet["setup"])
    names = sorted(specs)
    names_to_index = {name:i for i,name in enumerate(names)}
    full = (1 << len(names)) - 1
    peers = [0] * len(names)
    for left, right in fleet["separate"]:
        a,b = names_to_index[left],names_to_index[right]
        peers[a] |= 1 << b
        peers[b] |= 1 << a

    profiles = ("warm","cold","contention")
    def loads(worker, names):
        groups = {specs[name]["runtime"] for name in names}
        return [sum(specs[name]["seconds"][p] for name in names) +
                sum(fleet["setup"][worker][g][p] for g in groups) for p in profiles]

    incumbent = {w:[n for n in names if specs[n]["current"]==w] for w in worker_ids}
    upper = max(max(loads(w,ls)) for w,ls in incumbent.items())
    lower = max((sum(specs[n]["seconds"][p] for n in names)+len(worker_ids)-1)//len(worker_ids)
                for p in profiles)

    def candidates(worker, limit):
        worker_index = worker_ids.index(worker)
        eligible = [i for i,name in enumerate(names) if worker in specs[name]["eligible"]]
        setup = fleet["setup"][worker]
        memory_limit = fleet["cache_units"][worker]
        found = []
        def choose(next_index, mask, cold, warm, contention, groups, memory, changed, code):
            found.append((mask, cold+warm+contention, changed, code))
            for pos in range(next_index,len(eligible)):
                bit=eligible[pos]
                if peers[bit]&mask:
                    continue
                spec=specs[names[bit]]
                runtime=spec["runtime"]
                first=runtime not in groups
                new_memory=memory+(fleet["runtime_cache_units"][runtime] if first else 0)
                new_warm=warm+spec["seconds"]["warm"]+(setup[runtime]["warm"] if first else 0)
                new_cold=cold+spec["seconds"]["cold"]+(setup[runtime]["cold"] if first else 0)
                new_contention=contention+spec["seconds"]["contention"]+(setup[runtime]["contention"] if first else 0)
                if new_memory<=memory_limit and max(new_cold,new_warm,new_contention)<=limit:
                    choose(pos+1,mask|(1<<bit),new_cold,new_warm,new_contention,groups|{runtime},
                           new_memory,changed+spec["move_cost"]*(spec["current"]!=worker),
                           code+worker_index*len(worker_ids)**(len(names)-1-bit))
        choose(0,0,0,0,0,set(),0,0,0)
        return found

    def exact_cover(limit, optimize):
        from functools import reduce
        from operator import or_
        options = sorted((candidates(w,limit) for w in worker_ids),key=len)
        reachable = [reduce(or_,(mask for mask,*_ in rows),0) for rows in options]
        suffix = [0]*(len(worker_ids)+1)
        for i in range(len(worker_ids)-1,-1,-1):
            suffix[i]=reachable[i]|suffix[i+1]
        lookup = [{r[0]:r[1:] for r in row} for row in options]

        @lru_cache(maxsize=None)
        def choose(i, remaining):
            if remaining & ~suffix[i]:
                return None
            if i == len(worker_ids)-1:
                return lookup[i].get(remaining)
            mandatory=remaining & ~suffix[i+1]
            best = None
            for mask,cost,changed,code in options[i]:
                if mask & remaining != mask or mask & mandatory != mandatory:
                    continue
                tail = choose(i+1,remaining^mask)
                if tail is not None:
                    score = cost+tail[0], changed+tail[1], code+tail[2]
                    if not optimize:
                        return score
                    if best is None or score<best:
                        best=score
            return best
        return choose(0,full)

    while lower<upper:
        mid=(lower+upper)//2
        if exact_cover(mid,False) is None:
            lower=mid+1
        else:
            upper=mid
    total,changed,code=exact_cover(lower,True)
    assignments={}
    for name in reversed(names):
        code,digit=divmod(code,len(worker_ids))
        assignments[name]=worker_ids[digit]
    worker_seconds={}
    for w in worker_ids:
        local=[n for n in names if assignments[n]==w]
        worker_seconds[w]=dict(zip(profiles,loads(w,local)))
    return {"assignments":assignments,"worker_seconds":worker_seconds,
            "objective":{"worst_seconds":lower,"total_seconds":total,"moved":changed}}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
