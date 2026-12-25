"""Suffix optimization and independent counts by joining projected prefix/suffix sets."""
import csv
import json
import sys
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path


def local(images, tickets, phase, cfg):
    # Sweep images in sequence order and select unused tickets. A camera
    # cannot reuse a ticket or move towards an earlier host time in the burst.
    slots = ["-"] * len(tickets)
    plans = defaultdict(list)

    def explore(i, last, left, count, worst, cost):
        if i == len(images):
            plans[left, count, worst, cost].append(tuple(slots))
            return
        name, camera, base, color = images[i]
        explore(i+1, last, left, count, worst, cost)
        for j in range(last.get(camera,-1)+1, len(tickets)):
            at, _, kind = tickets[j]
            diff = abs(at-base-phase*cfg["tick_us"])
            if slots[j]=="-" and color==kind and diff<=cfg["max_error_us"]:
                slots[j] = name
                explore(i+1, last | {camera:j}, left+int(camera=="L"), count+1,
                        max(worst,diff),cost+diff)
                slots[j] = "-"

    explore(0, {}, 0, 0, 0, 0)
    return plans


def inputs():
    root = Path(__file__).resolve().parents[1] / "inputs"
    cfg = json.loads((root / "calibration.json").read_text("utf8"))

    def rows(name):
        with (root / f"{name}.csv").open(encoding="utf8") as f:
            return list(csv.reader(f))[1:]

    events = defaultdict(list)
    elapsed = Counter()
    for key,epoch,c,seq,counter,band,color in sorted(rows("reads"), key=lambda r:(r[2],int(r[3]))):
        tick = int(counter)
        while (tick-elapsed[c])//cfg["band_width_ticks"] < int(band):
            tick += cfg["modulus"]
        assert (tick-elapsed[c])//cfg["band_width_ticks"] == int(band)
        elapsed[c] = tick
        stamp = (tick+cfg["bias_ticks"][c])*cfg["tick_us"]
        events[int(epoch)].append((key,c,stamp,color))
    jobs = defaultdict(list)
    for key,epoch,at,color in rows("jobs"):
        jobs[int(epoch)].append((int(at),key,color))
    levels, ids = [], []
    pulses = sorted(tuple(map(int,row)) for row in rows("pulses"))
    for k,lo,hi in pulses:
        phases = [0] if k in (1,len(pulses)) else range(lo,hi+1)
        tickets = sorted(jobs[k])
        levels.append({d:local(events[k],tickets,d,cfg) for d in phases})
        ids.append([key for _,key,_ in tickets])
    return levels,ids,cfg


def optimal(levels, cfg):
    # In the first pass minimize maximum error at maximum cardinality.
    # In the second pass fix that bound and minimize sum, retaining ties.
    def build(limit):
        choices = []
        for level in levels:
            layer = defaultdict(dict)
            for phase,plans in level.items():
                for (left,n,peak,cost),codes in plans.items():
                    if limit is not None and peak>limit:
                        continue
                    value = (-n,peak if limit is None else cost)
                    best = layer[phase]
                    if left not in best or value<best[left][0]:
                        best[left] = (value,[])
                    if best[left][0]==value:
                        best[left][1].extend(codes)
            choices.append(layer)

        def options(k,state):
            last,steps,quota = state
            for d,plans in choices[k].items():
                shift = abs(d-last)
                if shift>1 or shift>steps:
                    continue
                for used,(value,words) in plans.items():
                    if used<=quota:
                        yield (d,steps-shift,quota-used),value,words

        @cache
        def best(k,state):
            last,steps,quota = state
            if k==len(levels):
                return (0,0) if state==(0,0,0) else None
            if abs(last)>steps or steps>len(levels)-k or (steps-last)%2:
                return None
            winner = None
            for dest,(loss,err),_ in options(k,state):
                tail = best(k+1,dest)
                if tail is not None:
                    combined = loss+tail[0],max(err,tail[1]) if limit is None else err+tail[1]
                    if winner is None or combined<winner:
                        winner=combined
            return winner

        start = 0,cfg["slew_steps"],cfg["left_total"]
        score = best(0,start)
        current = {start:1}
        layers = []
        if limit is not None:
            for k in range(len(levels)):
                arcs = defaultdict(list)
                next_counts = Counter()
                for state,n in current.items():
                    for dest,(loss,err),words in options(k,state):
                        tail=best(k+1,dest)
                        if tail is not None and (loss+tail[0],err+tail[1])==best(k,state):
                            next_counts[dest]+=n*len(words)
                            arcs[state].append((dest,words))
                layers.append(arcs)
                current=next_counts
        best.cache_clear()
        return score,layers,sum(current.values())

    (loss,peak),_,_ = build(None)
    (same,cost),graph,count = build(peak)
    assert same==loss
    return -loss,peak,cost,count,graph


def counts(graph, ids, routes):
    # Read from the last burst back to the first. A word in the projected
    # alphabet denotes a SET of all states compatible with that exact suffix.
    inverse = []
    for layer in graph:
        arcs = defaultdict(list)
        for src,connections in layer.items():
            for dest,labels in connections:
                names = {tuple(v[0] for v in word) for word in labels} if routes else labels
                arcs[dest].append((src,names))
        inverse.append(arcs)
    suffix = Counter({frozenset([(0,0,0)]):1})
    hints = []
    for layer in reversed(inverse):
        previous = Counter()
        links = []
        for group,n in suffix.items():
            origins = defaultdict(set)
            for state in group:
                for src,labels in layer[state]:
                    for label in labels:
                        origins[label].add(src)
            for label,nodes in origins.items():
                subset = frozenset(nodes)
                previous[subset]+=n
                links.append((subset,label,group))
        hints.append((links,suffix))
        suffix=previous
    total = sum(suffix.values())
    votes = defaultdict(Counter)
    heads = {s:1 for s in suffix}
    phase_rows = {}
    prefixes = {frozenset(graph[0]):1}
    for k,(links,tails) in enumerate(reversed(hints)):
        following = Counter()
        for src,label,target in links:
            following[target]+=heads[src]
            for name,val in zip(ids[k],label):
                votes[name][val]+=heads[src]*tails[target]
        heads=following
        if not routes:
            continue
        next_words = Counter()
        for group,count in prefixes.items():
            outgoing = defaultdict(set)
            for state in group:
                for dest,patterns in graph[k][state]:
                    for word in patterns:
                        outgoing[tuple(v[0] for v in word)].add(dest)
            for dests in outgoing.values():
                next_words[frozenset(dests)]+=count
        prefixes=next_words
        # A prefix and suffix can meet at several hidden states. Count each
        # resulting visible route once per DISTINCT compatible phase.
        row = Counter()
        for left,n in prefixes.items():
            for right,m in tails.items():
                if not left.isdisjoint(right):
                    for d in {state[0] for state in left & right}:
                        row[str(d)]+=n*m
        phase_rows[str(k+1)]=row
    return total,votes,phase_rows


def distinct(pairs):
    obj=dict(pairs)
    if len(pairs)!=len(obj):
        raise ValueError("duplicate key")
    return obj


def grade(workspace):
    levels,ids,cfg=inputs()
    matched,peak,cost,raw,graph=optimal(levels,cfg)
    nphotos,photos,_=counts(graph,ids,False)
    nroutes,routes,hints=counts(graph,ids,True)
    try:
        obj=json.loads((workspace/"out/audit.json").read_text("utf-8-sig"),object_pairs_hook=distinct)
    except (OSError,ValueError,RecursionError):
        obj={}
    if type(obj) is not dict:
        obj={}
    checks=[]
    for key,expected in (("matched",matched),("peak_us",peak),("error_us",cost),
                         ("full_count",raw),("photo_count",nphotos),("route_count",nroutes)):
        ok=type(obj.get(key)) is int and obj[key]==expected
        checks.append(dict(id=key,passed=ok,detail=f"{key} must equal {expected}"))
    for key,matrix in (("photos",photos),("routes",routes),("phase_routes",hints)):
        values=obj.get(key)
        if type(values) is not dict:
            values={}
        error=next((r for r in matrix if type(values.get(r)) is not dict
                    or dict(matrix[r]) != values[r]
                    or any(type(n) is not int for n in values[r].values())),None)
        ok=error is None and set(values)==set(matrix)
        detail=f"{key} requires exact sparse counts" if error is None else f"incorrect {key} row {error}"
        checks.append(dict(id=key,passed=ok,detail=detail))
    return checks


if __name__=="__main__":
    result=grade(Path(sys.argv[1]))
    ok=all(x["passed"] for x in result)
    print(json.dumps(dict(passed=ok,checks=result)))
    sys.exit(0 if ok else 1)
