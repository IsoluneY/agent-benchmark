"""Time-island factorization and local exhaustive search."""
import csv
import itertools
import json
import sys
from collections import Counter
from pathlib import Path


def read_inputs(root):
    cfg = json.loads((root / "calibration.json").read_text("utf-8"))
    with (root / "reads.csv").open(encoding="utf-8") as f:
        photos = sorted(csv.DictReader(f), key=lambda r: (r["camera"], int(r["seq"])))
    with (root / "jobs.csv").open(encoding="utf-8") as f:
        jobs = sorted(csv.DictReader(f), key=lambda r: (int(r["at_us"]), r["id"]))
    prev = Counter()
    cameras = sorted({r["camera"] for r in photos})
    for r in photos:
        c = r["camera"]
        first = prev[c] + int(r["gap_band"]) * cfg["band_width_ticks"]
        prev[c] = r["u"] = first + (int(r["counter"]) - first) % cfg["modulus"]
    choices = []
    for c in cameras:
        choices.append([(p, b) for p in cfg["period_us"] for b in cfg["bias_us"]
                        if all(a["min_us"] <= a["elapsed_ticks"] * p + b <= a["max_us"]
                               for a in cfg["beacons"] if a["camera"] == c)])
    models = (dict(zip(cameras, t)) for t in itertools.product(*choices))
    return photos, jobs, cfg["max_error_us"], models


def islands(photos, jobs, clocks, tol):
    """No candidate edge can cross a gap longer than tol. Each camera is monotone."""
    events = [(int(j["at_us"]), "J", i) for i, j in enumerate(jobs)]
    for i, r in enumerate(photos):
        p, b = clocks[r["camera"]]
        events.append((r["u"] * p + b, "P", i))
    block = []
    for event in sorted(events):
        if block and event[0] - block[-1][0] > tol:
            yield block
            block = []
        block.append(event)
    if block:
        yield block


def local(block, photos, jobs, tol):
    times = [(t, j) for t, kind, j in block if kind == "J"]
    edges = {}
    for stamp, kind, i in block:
        if kind == "P":
            edges[i] = [(j, abs(t-stamp)) for t, j in times if abs(t-stamp) <= tol
                        and photos[i]["mark"] == jobs[j]["mark"]]
    indices = sorted(edges)
    best, ways, histogram = (1, 0), 0, Counter()
    path = {}
    used = set()

    def visit(k, cost, last=-1):
        nonlocal best, ways, histogram
        if k == len(indices):
            value = (-len(path), cost)
            if value < best:
                best, ways, histogram = value, 0, Counter()
            if value == best:
                ways += 1
                histogram.update(path.items())
            return
        i = indices[k]
        if k and photos[i]["camera"] != photos[indices[k-1]]["camera"]:
            last = -1
        visit(k + 1, cost, last)
        for j, delta in edges[i]:
            if j > last and j not in used:
                used.add(j)
                path[i] = j
                visit(k + 1, cost + delta, j)
                used.remove(j)
                del path[i]

    visit(0, 0)
    return best, ways, histogram


def solve(workspace):
    photos, jobs, tol, models = read_inputs(workspace / "inputs")
    best = (1, 0)
    for model in models:
        score, count, parts = [0, 0], 1, []
        for group in islands(photos, jobs, model, tol):
            value, n, matches = local(group, photos, jobs, tol)
            score[0] += value[0]
            score[1] += value[1]
            count *= n
            parts.append((n, matches))
        if tuple(score) < best:
            best, options, total, support = tuple(score), [], 0, Counter()
        if tuple(score) == best:
            total += count
            options.append({**model, "count": count})
            for n, matches in parts:
                for pair, num in matches.items():
                    support[pair] += num * (count // n)
    rows = {r["id"]: {"ticks": r["u"], "jobs": {}, "unmatched": total} for r in photos}
    for (i, j), count in support.items():
        entry = rows[photos[i]["id"]]
        entry["jobs"][jobs[j]["id"]] = count
        entry["unmatched"] -= count
    return dict(matched=-best[0], error_us=best[1], solutions=total, clocks=options, reads=rows)


def deliver(workspace, report):
    (workspace / "out").mkdir(exist_ok=True)
    (workspace / "out/audit.json").write_text(json.dumps(report, indent=2) + "\n", "utf-8")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    deliver(root, solve(root))
