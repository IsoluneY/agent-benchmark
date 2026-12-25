"""Column DP for registration, forward search between successive observations."""
import itertools
import json
import sys
from collections import defaultdict, deque
from functools import cache
from pathlib import Path

# Global offsets for local +x and +y respectively, expressed as complex numbers.
BASIS = {
    "R0": (1, 1j), "R1": (1j, -1), "R2": (-1, -1j), "R3": (-1j, 1),
    "F0": (-1, 1j), "F1": (-1j, -1), "F2": (1, -1j), "F3": (1j, 1),
}


def position(scan, code, point):
    u, v = BASIS[code]
    return complex(*scan["pin"]) + u * point[0] + v * point[1]


def registration(scans, logs, gap):
    # The input graph links only pins in the same or adjacent surveyed columns.
    groups = defaultdict(list)
    for key in scans:
        groups[scans[key]["pin"][0]].append(key)
    columns = [groups[x] for x in sorted(groups)]
    index = {name: (i, j) for i, col in enumerate(columns) for j, name in enumerate(col)}
    assignments = [list(itertools.product(BASIS, repeat=len(c))) for c in columns]

    accepted = {}
    for item in logs:
        a, b = item["a"], item["b"]
        accepted[item["id"]] = {(u, v) for u in BASIS for v in BASIS if all(
            position(scans[a], u, x) == position(scans[b], v, y) for x, y in item["pairs"])}

    inner = [[0] * len(rows) for rows in assignments]
    # scores[k][left][right] includes only evidence linking columns k and k+1.
    scores = [[[0] * len(y) for _ in x] for x, y in zip(assignments, assignments[1:])]
    for item in logs:
        (i, a), (j, b) = index[item["a"]], index[item["b"]]
        pairs = accepted[item["id"]]
        w = item["weight"]
        if i == j:
            for k, row in enumerate(assignments[i]):
                if (row[a], row[b]) in pairs:
                    inner[i][k] += w
        else:
            if i > j:
                i, a, j, b = j, b, i, a
                pairs = {(v, u) for u, v in pairs}
            assert i + 1 == j
            for u, v in pairs:
                right = [k for k, row in enumerate(assignments[j]) if row[b] == v]
                for k, row in enumerate(assignments[i]):
                    if row[a] == u:
                        cells = scores[i][k]
                        for t in right:
                            cells[t] += w

    # Work backwards from every qualifying last column. The best prefix
    # conditional on the next column is a sharp bound for this suffix.
    prefix = [inner[0]]
    for i, edge in enumerate(scores):
        prefix.append([bonus + max(x+y for x,y in zip(prefix[-1], col))
                       for bonus, col in zip(inner[i+1], zip(*edge))])
    floor = max(prefix[-1]) - gap
    results = []

    def walk(i, nxt, score, suffix):
        if i < 0:
            code = "".join(suffix[key] for key in sorted(scans))
            results.append((score, code, suffix))
            return
        for j, maximum in enumerate(prefix[i]):
            base = score + (scores[i][j][nxt] if nxt is not None else 0)
            if maximum + base >= floor:
                row = dict(zip(columns[i], assignments[i][j]))
                walk(i-1, j, base + inner[i][j], row | suffix)

    walk(len(columns)-1, None, 0, {})
    return sorted(results, key=lambda r: (-r[0], r[1]))


def merge(scans, poses, spec):
    votes = defaultdict(lambda: [0, 0])
    for name, scan in scans.items():
        for y, row in enumerate(reversed(scan["rows"]), -7):
            for x, sign in enumerate(row, -7):
                if sign == "?":
                    continue
                cell = position(scan, poses[name], [x, y])
                weights = votes[scan["pass_id"], cell]
                side = int(sign == "#")
                weights[side] = max(weights[side], scan["weight"])
    board = {complex(x,y): 0 for x in range(spec["width"]) for y in range(spec["height"])}
    for (_, cell), (pos, neg) in votes.items():
        if cell in board:
            board[cell] += pos if pos > neg else -neg if neg > pos else 0
    return {z for z in board if board[z] >= spec["threshold"]}


def pose(value):
    x, y, d = value
    return complex(x,y), {"E": 1, "N": 1j, "W": -1, "S": -1j}[d]


def actions(spec, high):
    clear = {complex(x,y) for y,line in enumerate(reversed(spec["rows"]))
             for x,ch in enumerate(line) if ch == "."}
    for gate in spec["gates"]:
        if int(complex(*gate["probe"]) in high) != gate["open_bit"]:
            clear.discard(complex(*gate["cell"]))
    valid = {}
    for center in clear:
        for h in (1, -1, 1j, -1j):
            footprint = {center-h, center, center+h}
            if footprint <= clear:
                valid[center,h] = 5*len(footprint-high)
    start, goal = pose(spec["start"]), pose(spec["goal"])
    assert start in valid and goal in valid
    graph = {s: {} for s in valid}
    for z,d in valid:
        if (z,d) == goal:
            continue
        choices = [("F",z+d,d,10), ("B",z-d,d,14)]
        if all(z+x+1j*y in clear for x in (-1,0,1) for y in (-1,0,1)):
            choices += [("L",z,d*1j,17), ("R",z,-d*1j,17)]
        for token, pt, heading, cost in choices:
            dest = pt, heading
            if dest in valid:
                graph[z,d][token] = (dest, cost+valid[dest], None)
    for reader in spec["readers"]:
        s = pose(reader["state"])
        if s in graph and s != goal:
            bit = int(complex(*reader["probe"]) in high)
            graph[s]["X"] = (s, reader["fee"], bit)
    return graph


def add(front, new):
    """Retain every undominated cost vector on the current possible worlds."""
    if any(all(a<=b for a,b in zip(old,new)) for old in front):
        return False
    front[:] = [old for old in front if any(a<b for a,b in zip(old,new))]
    front.append(new)
    return True


def tradeoffs(graphs, start, goal, weights):
    @cache
    def visit(src, group):
        # A trip starts with a common motion sequence up to the next informative
        # read or the goal. Compare vectors only at equal endpoints.
        queue = deque([(src,(0,)*len(group))])
        reach = defaultdict(list)
        reach[src].append(queue[0][1])
        while queue:
            state, vector = queue.popleft()
            if vector not in reach[state]:
                continue
            for token, (dest, _, _) in graphs[group[0]][state].items():
                if token == "X" or any(token not in graphs[i][state] for i in group):
                    continue
                v = tuple(c+graphs[i][state][token][1] for i,c in zip(group,vector))
                if add(reach[dest], v):
                    queue.append((dest,v))

        ans = list(reach.get(goal, ()))
        for reader, costs in reach.items():
            if "X" not in graphs[group[0]][reader]:
                continue
            zeros, ones = [], []
            for i in group:
                _, fee, bit = graphs[i][reader]["X"]
                (ones if bit else zeros).append(i)
            if not zeros or not ones:
                continue
            # Every feedback split reduces the number of possible layouts.
            left = visit(reader,tuple(zeros))
            right = visit(reader,tuple(ones))
            for a,b in itertools.product(left,right):
                after = dict(zip(zeros+ones,a+b))
                for prefix in costs:
                    add(ans,tuple(cost+fee+after[i] for i,cost in zip(group,prefix)))
        return tuple(ans)

    vectors = visit(start,tuple(range(len(graphs))))
    pairs = {(max(v),sum(c*w for c,w in zip(v,weights))) for v in vectors}
    assert pairs
    return {p for p in pairs if not any(q != p and q[0]<=p[0] and q[1]<=p[1] for q in pairs)}


def distinct(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate key")
    return obj


def replay(row, graphs, start, goal, weights):
    n = len(graphs)
    traces, billed = row.get("actions"), row.get("energy")
    if type(traces) is not list or len(traces) != n or not all(type(t) is str for t in traces):
        return False, False, False, False, "one action string required per layout"
    # Since a policy is deterministic, an observation prefix fixes its motion
    # segment until the next read. Store that segment, including the final X.
    prefixes, children = {}, {}
    totals = []
    consistent, note = True, "each common observation history has one continuation"
    for i, commands in enumerate(traces):
        state, cost, node, j = start, 0, 0, 0
        for k, token in enumerate(commands):
            if token not in graphs[i][state]:
                return False, False, False, False, f"invalid action in layout {i+1}, step {k+1}"
            state, fee, bit = graphs[i][state][token]
            cost += fee
            if bit is not None or k+1 == len(commands):
                segment = commands[j:k+1]
                if prefixes.setdefault(node, segment) != segment:
                    consistent, note = False, f"incompatible decision for layout {i+1} after shared observations"
                if bit is not None:
                    node = children.setdefault((node, bit), len(children)+1)
                    j = k+1
        if state != goal:
            return False, False, False, False, f"layout {i+1} does not finish at the dock"
        totals.append(cost)
    metered = billed == totals and all(type(c) is int for c in billed)
    weighted = sum(x*y for x,y in zip(totals,weights))
    claims = (type(row.get("peak")) is int and row["peak"] == max(totals)
              and type(row.get("weighted")) is int and row["weighted"] == weighted)
    return True, consistent, metered, claims, note


def grade(workspace):
    root = Path(__file__).resolve().parents[1] / "inputs"

    def read(name):
        return json.loads((root / name).read_text("utf-8"))

    spec = read("mission.json")
    scans = {s["id"]: s for s in read("scans.json")}
    models = registration(scans,read("matches.json"),spec["gap"])
    graphs = [actions(spec,merge(scans,p,spec)) for _,_,p in models]
    weights = [score-models[0][0]+spec["gap"]+1 for score,_,_ in models]
    start, goal = pose(spec["start"]), pose(spec["goal"])
    target = tradeoffs(graphs,start,goal,weights)
    try:
        data = json.loads((workspace / "out/map.json").read_text("utf-8-sig"), object_pairs_hook=distinct)
    except (ValueError, OSError, RecursionError):
        data = {}
    if type(data) is not dict:
        data = {}
    checks = []

    def check(key, ok, why):
        checks.append(dict(id=key, passed=ok, detail=why))

    layouts = data.get("layouts")
    valid = (type(layouts) is list and len(layouts)==len(models)
             and all(type(a) is dict for a in layouts))
    codes = valid and all(a.get("code")==code for a,(_,code,_) in zip(layouts,models))
    scores = valid and all(type(a.get("score")) is int and a["score"]==s
                           for a,(s,_,_) in zip(layouts,models))
    check("layouts", codes, f"all {len(models)} admissible orientations in canonical order")
    check("scores", scores, "exact landmark consensus weight for each retained layout")
    rows = data.get("frontier")
    if type(rows) is not list or any(type(r) is not dict for r in rows):
        rows = []
    results = [replay(row,graphs,start,goal,weights) for row in rows]
    motion = bool(results) and all(r[0] for r in results)
    causal = motion and all(r[1] for r in results)
    note = next((r[-1] for r in results if not r[1]),None)
    check("motion", motion, "complete legal routes in every layout" if motion else note or "no policy")
    check("causality", causal, note or "no use of hidden layout or unobserved energy")
    check("energy", motion and all(r[2] for r in results), "recomputed individual costs in layout order")
    check("objectives", motion and all(r[3] for r in results), "peak and weighted sum agree with actual traces")
    pairs = [(r["peak"], r["weighted"]) for r in rows
             if type(r.get("peak")) is int and type(r.get("weighted")) is int]
    check("efficient", bool(rows) and len(rows)==len(pairs)==len(set(pairs)) and set(pairs)<=target,
          "only distinct nondominated objective pairs")
    check("complete", target<=set(pairs), f"all {len(target)} required objective pairs")
    return checks


if __name__ == "__main__":
    result = grade(Path(sys.argv[1]))
    ok = all(item["passed"] for item in result)
    print(json.dumps(dict(passed=ok, checks=result)))
    sys.exit(0 if ok else 1)
