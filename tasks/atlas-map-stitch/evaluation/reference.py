"""Find the best orientations by branch-and-bound. Plan on the fused grid."""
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


def align(scans, matches):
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
    winner = {}
    fixed = {}
    for a, b in values:
        fixed[a, b] = max(map(max, values[a, b]))

    def search(left, potential, alternatives=None):
        # For each unassigned pin keep its combined score against all assigned
        # neighbours. The upper bound ignores conflicts on wholly free edges.
        nonlocal score, winner
        bound = potential + sum(max(costs) for costs in left.values())
        if bound <= (score if alternatives is None else min(alternatives.values())):
            return
        if not left:
            if alternatives is None:
                score = bound
                winner = assignment.copy()
            else:
                for key in winner:
                    if winner[key] != assignment[key]:
                        alternatives[key] = max(alternatives[key], bound)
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
            search(updated, remaining + left[a][i], alternatives)
        del assignment[a]

    search({n: [0]*8 for n in pins}, upper)
    # One second pass shares work between all forbidden-orientation queries.
    # A subtree can be discarded only if it improves none of their incumbents.
    alternatives = {
        key: max(sum(m["weight"] for m in matches if agrees(pins, {**winner, key: code}, m))
                 for code in ORIENTATIONS if code != winner[key])
        for key in winner
    }
    search({n: [0]*8 for n in pins}, upper, alternatives)
    margins = {k: score - alt for k, alt in alternatives.items()}
    rejects = sorted(m["id"] for m in matches if not agrees(pins, winner, m))
    return winner, score, rejects, margins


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


def plan(grid, mission):
    headings = "NESW"
    delta = [(0,1), (1,0), (0,-1), (-1,0)]

    def state(name):
        x, y, h = mission[name]
        return x, y, headings.index(h)

    def deck(x, y, h):
        dx, dy = delta[h]
        return [(x-dx,y-dy), (x,y), (x+dx,y+dy)]

    def clear(points):
        return all(grid.get(p, 0) >= 3 for p in points)

    start, goal = state("start"), state("goal")
    assert clear(deck(*start))
    heap = [(0, start, "")]
    seen = set()
    while heap:
        cost, s, path = heappop(heap)
        if s in seen:
            continue
        seen.add(s)
        if s == goal:
            return cost, path
        x, y, h = s
        dx, dy = delta[h]
        moves = [("F", 10, (x+dx,y+dy,h)), ("B", 14, (x-dx,y-dy,h))]
        if clear(itertools.product(range(x-1,x+2), range(y-1,y+2))):
            moves += [("R", 17, (x,y,(h+1)%4)), ("L", 17, (x,y,(h-1)%4))]
        for ch, base, dest in moves:
            points = deck(*dest)
            if clear(points):
                penalty = 4 * sum(grid[p] < 5 for p in points)
                heappush(heap, (cost + base + penalty, dest, path + ch))
    raise ValueError("No path")


def solve(root):
    def load(filename):
        return json.loads((root / "inputs" / filename).read_text("utf-8"))

    mission = load("mission.json")
    scans = load("scans.json")
    matches = load("matches.json")
    poses, score, rejects, margins = align(scans, matches)
    grid = fuse(scans, poses, mission)
    cost, path = plan(grid, mission)
    rows = [[grid[x,y] for x in range(mission["width"])] for y in reversed(range(mission["height"]))]
    return dict(poses=poses, weight=score, margins=margins, rejected=rejects, grid=rows, energy=cost, actions=path)


def write(root, result):
    (root / "out").mkdir(exist_ok=True)
    (root / "out/map.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    work = Path(sys.argv[1])
    write(work, solve(work))
