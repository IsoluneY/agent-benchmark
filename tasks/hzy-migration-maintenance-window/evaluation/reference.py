"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve_schedule(inputs):
    jobs = inputs["jobs.json"]
    rules = inputs["windows.json"]
    slots = list(range(rules["start"],rules["end"]))
    crew = dict.fromkeys(slots,0)
    pools = {p:dict.fromkeys(slots,0) for p in rules["pool_limit"]}
    placed = {}
    best = None
    def place(index):
        nonlocal best
        if index == len(jobs):
            end = max(e for _,e in placed.values())
            weighted_end = sum(j["weight"] * placed[j["id"]][1] for j in jobs)
            starts = tuple(placed[j["id"]][0] for j in sorted(jobs,key=lambda j:j["id"]))
            rank = end,weighted_end,starts
            if best is None or rank < best[0]:
                best = rank,placed.copy(),crew.copy()
            return
        j = jobs[index]
        earliest = max([j["earliest"],*(placed[p][1] for p in j["after"])])
        latest_end = min(j["deadline"],best[0][0]) if best else j["deadline"]
        for start in range(earliest,latest_end-j["hours"]+1):
            end = start + j["hours"]
            active = range(start,end)
            if any(slot in rules["freeze"][j["pool"]] or
                   crew[slot] + j["crew"] > rules["crew"][slot-rules["start"]] or
                   pools[j["pool"]][slot] >= rules["pool_limit"][j["pool"]] for slot in active):
                continue
            placed[j["id"]]=(start,end)
            for slot in active:
                crew[slot]+=j["crew"]
                pools[j["pool"]][slot]+=1
            place(index+1)
            for slot in active:
                crew[slot]-=j["crew"]
                pools[j["pool"]][slot]-=1
            del placed[j["id"]]
    place(0)
    rank, placed, use = best
    return {"schedule":{job:{"start":s,"end":e} for job,(s,e) in placed.items()},
            "crew_by_hour":{str(h):v for h,v in use.items()},
            "objective":{"finish":rank[0],"weighted_completion":rank[1]}}

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve_schedule(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
