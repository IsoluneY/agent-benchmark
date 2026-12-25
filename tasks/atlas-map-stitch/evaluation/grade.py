"""Independent column DP for match evidence and reverse graph search for routing."""
import itertools
import json
import sys
from collections import defaultdict
from heapq import heappop, heappush
from pathlib import Path

# Global offsets for local +x and +y respectively, expressed as complex numbers.
BASIS = {
    "R0": (1, 1j), "R1": (1j, -1), "R2": (-1, -1j), "R3": (-1j, 1),
    "F0": (-1, 1j), "F1": (-1j, -1), "F2": (1, -1j), "F3": (1j, 1),
}


def position(scan, code, point):
    u, v = BASIS[code]
    return complex(*scan["pin"]) + u * point[0] + v * point[1]


def registration(scans, logs):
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

    # Prefix and suffix both include the queried column. Subtract it once to
    # obtain the optimum conditional on a particular assignment of that column.
    prefix = [inner[0]]
    for i, edge in enumerate(scores):
        prefix.append([bonus + max(x+y for x, y in zip(prefix[-1], col))
                       for bonus, col in zip(inner[i+1], zip(*edge))])
    best = max(prefix[-1])
    poses, margins = {}, {}
    suffix = inner[-1]
    for i in reversed(range(len(columns))):
        values = [x+y-z for x, y, z in zip(prefix[i], suffix, inner[i])]
        assert values.count(best) == 1
        winner = assignments[i][values.index(best)]
        for j, key in enumerate(columns[i]):
            poses[key] = winner[j]
            alt = max(val for row, val in zip(assignments[i], values) if row[j] != winner[j])
            margins[key] = best - alt
        if i:
            suffix = [bonus + max(x+y for x, y in zip(suffix, row))
                      for bonus, row in zip(inner[i-1], scores[i-1])]
    rejected = {m["id"] for m in logs
                if (poses[m["a"]], poses[m["b"]]) not in accepted[m["id"]]}
    return poses, best, rejected, margins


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
    rows = [[board[complex(x,y)] for x in range(spec["width"])]
            for y in reversed(range(spec["height"]))]
    return board, rows


def route(spec, board, path):
    def dock(key):
        x, y, name = spec[key]
        return complex(x,y), {"N": 1j, "E": 1, "S": -1j, "W": -1}[name]

    valid = {z for z, value in board.items() if value >= 3}
    toll = {}
    for pos in valid:
        for direction in [1, -1, 1j, -1j]:
            cells = {pos-direction, pos, pos+direction}
            if cells <= valid:
                toll[pos, direction] = 4 * sum(board[c] <= 4 for c in cells)
    graph = defaultdict(dict)
    reverse = defaultdict(list)
    for z, d in toll:
        choices = [("F", z+d, d, 10), ("B", z-d, d, 14)]
        if all(z+x+y*1j in valid for x in (-1, 0, 1) for y in (-1, 0, 1)):
            choices += [("L", z, d*1j, 17), ("R", z, -d*1j, 17)]
        for action, pos, heading, base in choices:
            dest = (pos, heading)
            if dest in toll:
                cost = base + toll[dest]
                graph[z, d][action] = dest, cost
                reverse[dest].append(((z, d), cost))

    start, end = dock("start"), dock("goal")
    queue = [(0, 0, end)]
    seen = set()
    ids = itertools.count(1)
    while queue:
        best, _, current = heappop(queue)
        if current == start:
            break
        if current in seen:
            continue
        seen.add(current)
        for source, cost in reverse[current]:
            heappush(queue, (best+cost, next(ids), source))
    else:
        raise ValueError("Disconnected mission")

    state, used = start, 0
    if not isinstance(path, str):
        return False, None, best, "actions must be a string"
    for i, action in enumerate(path, 1):
        if action not in graph[state]:
            return False, None, best, f"invalid transition at step {i}"
        state, cost = graph[state][action]
        used += cost
    return state == end, used, best, "route must reach the goal with the required heading"


def distinct(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("duplicate key")
    return obj


def grade(workspace):
    root = Path(__file__).resolve().parents[1] / "inputs"

    def read(name):
        return json.loads((root / name).read_text("utf-8"))

    spec = read("mission.json")
    scans = {s["id"]: s for s in read("scans.json")}
    poses, weight, rejected, margins = registration(scans, read("matches.json"))
    board, grid = merge(scans, poses, spec)
    try:
        data = json.loads((workspace / "out/map.json").read_text("utf-8-sig"), object_pairs_hook=distinct)
    except (ValueError, OSError, RecursionError):
        data = {}
    if type(data) is not dict:
        data = {}
    checks = []

    def check(key, ok, why):
        checks.append(dict(id=key, passed=ok, detail=why))

    check("poses", data.get("poses") == poses, "globally optimal orientation of every scan")
    check("weight", type(data.get("weight")) is int and data["weight"] == weight,
          f"total accepted report weight {weight}")
    ids = data.get("rejected")
    check("rejected", type(ids) is list and len(ids) == len(rejected)
          and all(type(i) is str for i in ids) and set(ids) == rejected,
          "complete rejected ID set, without duplicates")
    diffs = data.get("margins")
    check("margins", diffs == margins and all(type(x) is int for x in diffs.values()),
          "best alternative for each pin after re-optimizing the other orientations")
    rows = data.get("grid")
    check("grid", rows == grid and all(type(x) is int for row in rows for x in row),
          "signed consensus after combining scans per pass, north first")
    legal, cost, minimum, note = route(spec, board, data.get("actions"))
    check("route", legal, note)
    check("energy", legal and type(data.get("energy")) is int and data["energy"] == cost,
          "reported energy agrees with the completed legal trip")
    check("optimal", legal and cost == minimum, f"minimum feasible energy {minimum}")
    return checks


if __name__ == "__main__":
    result = grade(Path(sys.argv[1]))
    ok = all(item["passed"] for item in result)
    print(json.dumps(dict(passed=ok, checks=result)))
    sys.exit(0 if ok else 1)
