"""Stage the bottleneck, then determinize the two projections of the optimal DAG."""
import csv
import json
import sys
from functools import cache
from collections import Counter, defaultdict
from pathlib import Path


def read(root):
    def table(name):
        with (root / (name+".csv")).open(encoding="utf8") as f:
            return list(csv.DictReader(f))

    config = json.loads((root / "calibration.json").read_text("utf8"))
    groups = {}
    for row in sorted(table("pulses"),key=lambda r:int(r["epoch"])):
        groups[int(row["epoch"])] = (range(int(row["lo"]),int(row["hi"])+1),[],[])
    clocks = Counter()
    for shot in sorted(table("reads"),key=lambda r:int(r["seq"])):
        name = shot["camera"]
        first = clocks[name] + config["band_width_ticks"]*int(shot["gap_band"])
        clocks[name] = first+(int(shot["counter"])-first)%config["modulus"]
        shot["base"] = clocks[name]+config["bias_ticks"][name]
        groups[int(shot["epoch"])][1].append(shot)
    for job in sorted(table("jobs"),key=lambda r:(int(r["at_us"]),r["id"])):
        groups[int(job["epoch"])][2].append(job)
    return config, list(groups.values())


def block(photos, jobs, phase, cfg):
    edges = []
    for job in jobs:
        row = []
        for s in photos:
            stamp = (s["base"]+phase)*cfg["tick_us"]
            e = abs(stamp-int(job["at_us"]))
            if s["mark"] == job["mark"] and e <= cfg["max_error_us"]:
                row.append((s["id"],s["camera"],int(s["seq"]),e))
        edges.append(row)
    traces = defaultdict(list)

    def walk(k, last, code, left, count, peak, cost):
        if k == len(jobs):
            traces[left,-count,peak,cost].append(code)
            return
        walk(k+1,last,code+("-",),left,count,peak,cost)
        for key,c,seq,e in edges[k]:
            if seq > last.get(c,0):
                walk(k+1,last|{c:seq},code+(key,),left+(c=="L"),count+1,max(peak,e),cost+e)

    walk(0,{},(),0,0,0,0)
    return traces


def best_blocks(raw,cap):
    out = {}
    for (left,loss,peak,cost),codes in raw.items():
        if peak > cap:
            continue
        score = loss,cost
        if left not in out or score < out[left][0]:
            out[left] = (score,[])
        if score == out[left][0]:
            out[left][1].extend(codes)
    return out


def optimize(raw,cap,cfg):
    levels = [{(0,0,0):(0,0)}]
    links = []
    steps, quota = cfg["slew_steps"], cfg["left_total"]
    for k,records in enumerate(raw):
        candidates = {d:best_blocks(items,cap) for d,items in records.items()}
        scores, parents = {}, defaultdict(list)
        remain = len(raw)-k-1
        for src,(loss,cost) in levels[-1].items():
            before,spent,left = src
            for d in (before-1,before,before+1):
                done = spent+(d!=before)
                if done>steps or steps-done>remain or abs(d)>min(steps-done,remain):
                    continue
                if d not in candidates or (not k and d):
                    continue
                for l,((a,b),codes) in candidates[d].items():
                    if left+l>quota:
                        continue
                    key = d,done,left+l
                    score = loss+a,cost+b
                    if key not in scores or score<scores[key]:
                        scores[key] = score
                        parents[key] = []
                    if score == scores[key]:
                        parents[key].append((src,codes))
        levels.append(scores)
        links.append(parents)
    goal = (0,steps,quota)
    if goal not in levels[-1]:
        return None
    active = {goal}
    graph = []
    for layer in reversed(links):
        transitions = defaultdict(list)
        for dst in active:
            for src,codes in layer[dst]:
                transitions[src].append((dst,codes))
        active = set(transitions)
        graph.append(transitions)
    return levels[-1][goal], graph[::-1]


def project(graph,cameras=False):
    machine = []
    current = {frozenset([(0,0,0)])}
    for layer in graph:
        step = {}
        for state in current:
            by_label = defaultdict(set)
            for src in state:
                for dest,words in layer[src]:
                    for word in words:
                        label = tuple(x[0] for x in word) if cameras else word
                        by_label[label].add(dest)
            step[state] = {label:frozenset(nodes) for label,nodes in by_label.items()}
        machine.append(step)
        current = {s for row in step.values() for s in row.values()}
    return machine


def tally(machine,groups):
    ways = {frozenset([(0,0,0)]):1}
    prefixes = []
    for layer in machine:
        prefixes.append(ways)
        nxt = Counter()
        for src,m in ways.items():
            for dest in layer[src].values():
                nxt[dest]+=m
        ways = nxt
    total = sum(ways.values())
    suffix = {s:1 for s in ways}
    histogram = defaultdict(Counter)
    for k in reversed(range(len(machine))):
        prev = Counter()
        for src,row in machine[k].items():
            for label,dest in row.items():
                prev[src] += suffix[dest]
                for job,part in zip(groups[k][2],label):
                    histogram[job["id"]][part] += prefixes[k][src]*suffix[dest]
        suffix = prev
    return total,histogram


def conditioned(graph, routes):
    # Only filter at the target boundary. A projected prefix still carries a
    # SET of possible clock histories. For the suffix, count the union of all
    # compatible route words once, regardless of the number of hidden paths.
    @cache
    def tails(k, state):
        if k == len(graph):
            return 1
        if state in routes[k]:
            return sum(tails(k+1,v) for v in routes[k][state].values())
        reach = defaultdict(set)
        for src in state:
            for dst, words in graph[k][src]:
                for word in words:
                    reach[tuple(x[0] for x in word)].add(dst)
        return sum(tails(k+1,frozenset(v)) for v in reach.values())

    ways = {frozenset([(0,0,0)]):1}
    out = {}
    for k, layer in enumerate(routes):
        next_ways = Counter()
        for state,count in ways.items():
            for dest in layer[state].values():
                next_ways[dest]+=count
        ways = next_ways
        row = Counter()
        for state,count in ways.items():
            for d in {x[0] for x in state}:
                restricted = frozenset(x for x in state if x[0] == d)
                row[str(d)] += count*tails(k+1, restricted)
        out[str(k+1)] = row
    return out


def solve(root):
    cfg, groups = read(root / "inputs")
    raw = [{d:block(p,j,d,cfg) for d in phases} for phases,p,j in groups]
    threshold = cfg["max_error_us"]
    (loss,_),_ = optimize(raw,threshold,cfg)
    for peak in range(0,threshold+1,cfg["tick_us"]):
        setting = optimize(raw,peak,cfg)
        if setting and setting[0][0]==loss:
            (_,cost),graph = setting
            break
    ways = {(0,0,0):1}
    for layer in graph:
        nxt = Counter()
        for node,edges in layer.items():
            for to,codes in edges:
                nxt[to]+=ways[node]*len(codes)
        ways=nxt
    photos,photo_votes = tally(project(graph),groups)
    router = project(graph,True)
    routes,route_votes = tally(router,groups)
    return dict(matched=-loss,peak_us=peak,error_us=cost,full_count=sum(ways.values()),
                photo_count=photos,route_count=routes,photos=photo_votes,routes=route_votes,
                phase_routes=conditioned(graph,router))


def deliver(root,data):
    (root/"out").mkdir(exist_ok=True)
    (root/"out/audit.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf8")


if __name__ == "__main__":
    workspace = Path(sys.argv[1])
    deliver(workspace,solve(workspace))
