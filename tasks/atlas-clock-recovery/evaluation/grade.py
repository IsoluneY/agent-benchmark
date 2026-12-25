"""Independent verification by a dynamic program sweeping jobs in station order."""
import csv
import itertools
import json
import sys
from collections import Counter
from functools import cache
from pathlib import Path


def evaluate_model(slots, events, model, tolerance):
    # The only history needed for each camera is its most recent matched sequence
    # number. A sequence no longer usable by any future job can be forgotten.
    edges = [[] for _ in slots]
    for c, (p, b) in enumerate(model):
        for seq, elapsed, mark, image in events[c]:
            stamp = p * elapsed + b
            for k, (t, job, required) in enumerate(slots):
                delta = abs(stamp - t)
                if mark == required and delta <= tolerance:
                    edges[k].append((c, seq, (image, job), delta))
    minima = [[10**9] * len(events)]
    for candidates in reversed(edges):
        row = minima[-1].copy()
        for c, seq, _, _ in candidates:
            row[c] = min(row[c], seq)
        minima.append(row)
    minima.reverse()

    def moves(k, state):
        for c, seq, pair, cost in [(-1, 0, None, 0)] + edges[k]:
            nxt = list(state)
            if c >= 0:
                if seq <= state[c]:
                    continue
                nxt[c] = seq
            key = tuple(v if v >= limit else 0 for v, limit in zip(nxt, minima[k+1]))
            yield key, pair, cost

    @cache
    def suffix(k, state):
        if k == len(slots):
            return (0, 0), 1
        best = (1, 0)
        count = 0
        for nxt, pair, error in moves(k, state):
            (miss, cost), n = suffix(k+1, nxt)
            score = (miss - int(pair is not None), cost + error)
            if score < best:
                best, count = score, n
            elif score == best:
                count += n
        return best, count

    initial = (0,) * len(events)
    objective, count = suffix(0, initial)
    active = {initial: 1}
    support = Counter()
    for k in range(len(slots)):
        following = Counter()
        for state, paths in active.items():
            for nxt, pair, error in moves(k, state):
                (miss, cost), n = suffix(k+1, nxt)
                if (miss - int(pair is not None), cost + error) == suffix(k, state)[0]:
                    following[nxt] += paths
                    if pair:
                        support[pair] += n * paths
        active = following
    suffix.cache_clear()
    return objective, count, support


def truth():
    root = Path(__file__).resolve().parents[1] / "inputs"
    meta = json.loads((root / "calibration.json").read_text("utf-8"))
    cameras = sorted({a["camera"] for a in meta["beacons"]})
    allowed = []
    for name in cameras:
        pairs = set(itertools.product(meta["period_us"], meta["bias_us"]))
        for anchor in meta["beacons"]:
            if anchor["camera"] == name:
                pairs = {(p,b) for p,b in pairs
                         if anchor["min_us"]-b <= anchor["elapsed_ticks"]*p <= anchor["max_us"]-b}
        allowed.append(pairs)
    with (root / "jobs.csv").open(encoding="utf-8") as f:
        slots = sorted((int(t), job, mark) for job, t, mark in list(csv.reader(f))[1:])
    with (root / "reads.csv").open(encoding="utf-8") as f:
        records = sorted(csv.DictReader(f), key=lambda r: int(r["seq"]))
    events, ticks = [], {}
    for name in cameras:
        elapsed = 0
        events.append([])
        for rec in records:
            if rec["camera"] != name:
                continue
            target = int(rec["counter"])
            band = int(rec["gap_band"])
            while (target - elapsed) // meta["band_width_ticks"] < band:
                target += meta["modulus"]
            assert (target - elapsed) // meta["band_width_ticks"] == band
            ticks[rec["id"]] = elapsed = target
            events[-1].append((int(rec["seq"]), elapsed, rec["mark"], rec["id"]))
    best = (1, 0)
    hist = Counter()
    combos = {}
    for model in itertools.product(*allowed):
        score, n, support = evaluate_model(slots, events, model, meta["max_error_us"])
        if score < best:
            hist.clear()
            combos.clear()
            best = score
        if score == best:
            combos[model] = n
            hist.update(support)
    jobs = {key: {} for key in ticks}
    for (key, job), n in hist.items():
        jobs[key][job] = n
    total = sum(combos.values())
    misses = {key: total - sum(v.values()) for key, v in jobs.items()}
    return cameras, -best[0], best[1], total, combos, ticks, jobs, misses


def distinct(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate key")
    return result


def integer_map(value):
    return type(value) is dict and all(type(n) is int for n in value.values())


def valid_models(data, cameras, expected):
    if not isinstance(data, list) or len(data) != len(expected):
        return False
    rows = {}
    for v in data:
        if type(v) is not dict or type(v.get("count")) is not int:
            return False
        if not all(type(v.get(c)) is list and len(v[c]) == 2 and
                   all(type(n) is int for n in v[c]) for c in cameras):
            return False
        rows[tuple(tuple(v[c]) for c in cameras)] = v["count"]
    return rows == expected


def grade(workspace):
    try:
        data = json.loads((workspace / "out/audit.json").read_text("utf-8-sig"),
                          object_pairs_hook=distinct)
    except (OSError, ValueError, RecursionError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    cameras, matched, error, total, combos, ticks, jobs, misses = truth()
    output = data.get("reads")
    if not isinstance(output, dict) or not all(type(v) is dict for v in output.values()):
        output = {}
    checks = []

    def check(key, ok, field, expected):
        checks.append(dict(id=key, passed=ok, detail=field if ok else f"{field}, expected {expected}"))

    def compare(key, field, target, valid):
        bad = [k for k in target if k not in output or not valid(output[k].get(field))
               or output[k][field] != target[k]]
        check(key, not bad and set(output) == set(target), field,
              f"{bad[0]} = {target[bad[0]]}" if bad else "no additional camera rows")

    compare("counter_recovery", "ticks", ticks, lambda n: type(n) is int)
    for key, target in (("matched", matched), ("error_us", error), ("solutions", total)):
        check(key, type(data.get(key)) is int and data[key] == target, key, target)
    check("clock_counts", valid_models(data.get("clocks"), cameras, combos),
          "optimal clock models and their multiplicities", f"{len(combos)} models with exact counts")
    compare("pair_support", "jobs", jobs, integer_map)
    compare("unmatched_support", "unmatched", misses, lambda n: type(n) is int)
    return checks


if __name__ == "__main__":
    reports = grade(Path(sys.argv[1]))
    ok = all(r["passed"] for r in reports)
    print(json.dumps(dict(passed=ok, checks=reports)))
    sys.exit(0 if ok else 1)
