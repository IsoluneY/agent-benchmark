"""Branch-and-bound registration and reverse search with vector costs."""
import itertools
import json
import sys
from collections import defaultdict
from heapq import heappop, heappush
from pathlib import Path


ORIENTATIONS = [prefix + str(i) for prefix in "RF" for i in range(4)]


def project(pin, code, point):
    x, y = point
    if code[0] == "F":
        x = -x
    for _ in range(int(code[1])):
        x, y = -y, x
    return pin[0] + x, pin[1] + y


def agrees(pins, pose, report):
    a, b = report["a"], report["b"]
    return all(project(pins[a], pose[a], u) == project(pins[b], pose[b], v)
               for u, v in report["pairs"])


def align(scans, matches, gap):
    pins = {s["id"]: s["pin"] for s in scans}
    edges = defaultdict(list)
    for m in matches:
        edges[tuple(sorted([m["a"], m["b"]]))].append(m)
    neighbors = {s: set() for s in pins}
    values = {}
    for (a, b), logs in edges.items():
        neighbors[a].add(b)
        neighbors[b].add(a)
        scores = [[sum(m["weight"] for m in logs if agrees(pins, {a:x, b:y}, m))
                   for y in ORIENTATIONS] for x in ORIENTATIONS]
        values[a, b] = scores
        values[b, a] = list(zip(*scores))
    upper = sum(max(map(max, values[a, b])) for a, b in edges)
    score = -1
    assignment = {}
    fixed = {(a,b): max(map(max, rows)) for (a,b), rows in values.items()}

    def search(left, potential, options=None):
        # For each unassigned pin keep its combined score against all assigned
        # neighbours. The upper bound ignores conflicts on wholly free edges.
        nonlocal score
        bound = potential + sum(max(costs) for costs in left.values())
        if bound <= (score if options is None else score-gap-1):
            return
        if not left:
            if options is None:
                score = bound
            else:
                options.append((bound,assignment.copy()))
            return
        a = max(left, key=lambda i: (max(left[i]), len(neighbors[i]), i))
        adjacent = neighbors[a].intersection(left)
        remaining = potential - sum(fixed[a, b] for b in adjacent)
        for i in sorted(range(8), key=lambda z: left[a][z], reverse=True):
            assignment[a] = ORIENTATIONS[i]
            updated = left.copy()
            del updated[a]
            for b in adjacent:
                updated[b] = [x + y for x, y in zip(left[b], values[a, b][i])]
            search(updated, remaining + left[a][i], options)
        del assignment[a]

    search({n: [0]*8 for n in pins}, upper)

    # Count an exact-bound assignment too. All scores are integral.
    options = []
    search({n: [0]*8 for n in pins}, upper, options)
    return sorted(options, key=lambda t: (-t[0], signature(t[1])))


def signature(pose):
    return "".join(pose[i] for i in sorted(pose))


def fuse(scans, poses, mission):
    evidence = defaultdict(lambda: defaultdict(list))
    for s in scans:
        for row, line in enumerate(s["rows"]):
            for col, value in enumerate(line):
                if value != "?":
                    point = project(s["pin"], poses[s["id"]], (col-7, 7-row))
                    evidence[point][s["pass_id"]].append(s["weight"] * (1 if value == "." else -1))

    def vote(weights):
        strongest = max(weights, key=abs)
        return 0 if -strongest in weights else strongest

    return {(x,y): sum(vote(weights) for weights in evidence[x,y].values())
            for x in range(mission["width"]) for y in range(mission["height"])}


def plan(grids, mission):
    from functools import cache

    headings = "NESW"
    delta = [(0,1), (1,0), (0,-1), (-1,0)]
    worlds = tuple(range(len(grids)))

    def marker(point):
        return {i for i, grid in enumerate(grids) if grid[tuple(point)] >= mission["threshold"]}

    def state(row):
        x, y, h = row
        return x, y, headings.index(h)

    def deck(x, y, h):
        dx, dy = delta[h]
        return {(x-dx,y-dy), (x,y), (x+dx,y+dy)}

    gates = {}
    for g in mission["gates"]:
        high = marker(g["probe"])
        gates[tuple(g["cell"])] = set(worlds) - high if g["open_bit"] else high
    stations = [(state(r["state"]), marker(r["probe"]), r["fee"]) for r in mission["readers"]]
    start, goal = state(mission["start"]), state(mission["goal"])
    lanes = {(x,y) for y,row in enumerate(reversed(mission["rows"]))
             for x,ch in enumerate(row) if ch == "."}
    reverse = defaultdict(list)
    for x,y in lanes:
        for h, (dx,dy) in enumerate(delta):
            source = x,y,h
            if not deck(*source) <= lanes or source == goal:
                continue
            moves = [("F", 10, (x+dx,y+dy,h)), ("B", 14, (x-dx,y-dy,h))]
            sweep = set(itertools.product(range(x-1,x+2), range(y-1,y+2)))
            if sweep <= lanes:
                moves += [("R", 17, (x,y,(h+1)%4)), ("L", 17, (x,y,(h-1)%4))]
            for ch, base, dest in moves:
                cells = deck(*dest)
                if cells <= lanes:
                    space = sweep if ch in "RL" else cells | deck(*source)
                    blocked = set().union(*(gates.get(p,set()) for p in space))
                    costs = [base + 5 * sum(grid[p]<mission["threshold"] for p in cells)
                             for grid in grids]
                    reverse[dest].append((source,ch,costs,blocked))

    def leq(a,b):
        return all(x<=y for x,y in zip(a,b))

    # All worlds in a group have the same observable history. Keep full cost
    # vectors until the root: the prefix can change which world is the worst.
    @cache
    def policies(group):
        labels = defaultdict(dict)
        queue = []

        def add(s, costs, paths):
            rows = labels[s]
            if any(leq(old, costs) for old in rows):
                return
            for old in list(rows):
                if leq(costs,old):
                    del rows[old]
            rows[costs] = paths
            heappush(queue, (sum(costs),s,costs))

        add(goal,(0,)*len(group),("",)*len(group))
        # Ending at a reader costs its fee plus a continuation in each
        # strictly smaller information set. Blind moves propagate backwards.
        for place, high, fee in stations:
            yes = tuple(i for i in group if i in high)
            no = tuple(i for i in group if i not in high)
            if not yes or not no:
                continue
            for a,p in policies(yes)[place].items():
                for b,q in policies(no)[place].items():
                    c = dict(zip(yes+no,a+b))
                    w = dict(zip(yes+no,p+q))
                    add(place, tuple(c[i]+fee for i in group), tuple("X"+w[i] for i in group))
        while queue:
            _,s,costs = heappop(queue)
            if costs not in labels[s]:
                continue
            for src,ch,step,blocked in reverse[s]:
                if not blocked.isdisjoint(group):
                    continue
                add(src,tuple(v+step[i] for i,v in zip(group,costs)),
                    tuple(ch+w for w in labels[s][costs]))
        return {s: labels[s] for s in [start]+[p for p,_,_ in stations]}

    return policies(worlds)[start]


def front(outcomes, weights):
    frontier, low = [], float("inf")
    for worst, total, costs, traces in sorted((max(key), sum(a*b for a,b in zip(key,weights)), key, paths)
                                             for key, paths in outcomes.items()):
        if total < low:
            low = total
            frontier.append((worst,total,costs,traces))
    return frontier


def solve(root):
    def load(filename):
        return json.loads((root / "inputs" / filename).read_text("utf-8"))

    mission = load("mission.json")
    scans = load("scans.json")
    matches = load("matches.json")
    models = align(scans,matches,mission["gap"])
    grids = [fuse(scans,p,mission) for s,p in models]
    outcomes = plan(grids,mission)
    weights = [s-models[0][0]+mission["gap"]+1 for s,p in models]
    frontier = [
        dict(peak=w,weighted=t,energy=list(costs),actions=list(paths))
        for w,t,costs,paths in front(outcomes,weights)
    ]
    return dict(layouts=[dict(code=signature(p), score=s) for s,p in models], frontier=frontier)


def write(root, result):
    (root / "out").mkdir(exist_ok=True)
    (root / "out/map.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    work = Path(sys.argv[1])
    write(work, solve(work))
