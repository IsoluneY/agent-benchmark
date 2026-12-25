"""Walk visible layers from front to back. Use shortest paths over reel page boundaries."""
import csv
import json
import math
import sys
from collections import Counter
from fractions import Fraction
from functools import cache
from pathlib import Path

from residency import audit

INPUT = Path(__file__).resolve().parents[1] / "inputs"


def rows(name):
    with (INPUT / name).open(encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


REELS = {r["reel"]: {k: int(v) for k, v in r.items() if k != "reel"} for r in rows("reels.csv")}
CUT = json.loads((INPUT / "cut.json").read_text(encoding="utf-8"))


@cache
def contributions(name, frame):
    if name in REELS:
        return {(name, frame): 1} if 0 <= frame < REELS[name]["frames"] else {}
    exposure = Counter()
    remaining = Fraction(1)
    if 0 <= frame < CUT[name]["length"]:
        for src, start, end, offset, num, den, first, last in reversed(CUT[name]["layers"]):
            if start <= frame < end and remaining:
                pos = math.floor(offset + Fraction((frame-start) * num, den))
                gain = remaining * Fraction((end-1-frame)*first + (frame-start)*last, 100*(end-start-1))
                for key, weight in contributions(src, pos).items():
                    exposure[key] += gain * weight
                    remaining -= gain * weight
    return +exposure


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    except (ValueError, OSError, RecursionError):
        return None


def parse(frame):
    items = {}
    if not isinstance(frame, list):
        return None
    for entry in frame:
        if not isinstance(entry, list) or len(entry) != 4:
            return None
        reel, t, n, d = entry
        if (not isinstance(reel, str) or any(type(x) is not int for x in [t, n, d])
                or min(n, d) <= 0 or (reel, t) in items):
            return None
        items[reel, t] = Fraction(n, d)
    return items


def qc(frames):
    flags = rows("flags.csv")
    review = {}
    for name in sorted({row["flag"] for row in flags}):
        spans = []
        for time, frame in enumerate(frames):
            weight = sum(v for (r, f), v in frame.items()
                         if any(row["flag"] == name and row["reel"] == r and
                                int(row["start"]) <= f < int(row["end"]) for row in flags))
            if weight >= Fraction(1, 4):
                if spans and spans[-1][1] == time:
                    spans[-1][1] += 1
                else:
                    spans.append([time, time+1])
        review[name] = spans
    return review


def demand(frames):
    pages = set()
    for frame in frames:
        for reel, pos in frame:
            spec = REELS[reel]
            low = max(pos - spec["handle"], 0)
            high = min(pos + spec["handle"], spec["frames"] - 1)
            pages.update((reel, j) for j in range(low//spec["page"], high//spec["page"] + 1))
    return pages


def optimum(required):
    total = 0
    for name, r in REELS.items():
        size = r["frames"] // r["page"]
        costs = [0] + [math.inf] * size
        for i in range(size):
            if (name, i) not in required:
                costs[i+1] = min(costs[i+1], costs[i])
            for j in range(i+1, min(size, i+r["limit"])+1):
                costs[j] = min(costs[j], costs[i] + r["setup"] + (j-i)*r["rate"])
        total += costs[-1]
    return total


def price(pull):
    if not isinstance(pull, dict) or not isinstance(pull.get("orders"), list):
        return None, set()
    used, total = set(), 0
    for item in pull["orders"]:
        if not isinstance(item, list) or len(item) != 3:
            return None, set()
        name, low, high = item
        if not isinstance(name, str) or name not in REELS or type(low) != int or type(high) != int:
            return None, set()
        r = REELS[name]
        step = r["page"]
        if (not 0 <= low < high <= r["frames"] or low % step or high % step
                or high-low > r["limit"]*step):
            return None, set()
        block = {(name, i//step) for i in range(low, high, step)}
        if not used.isdisjoint(block):
            return None, set()
        used.update(block)
        total += r["setup"] + len(block)*r["rate"]
    return total, used


def grade(out):
    frames = [contributions("master", i) for i in range(CUT["master"]["length"])]
    mix = read(out / "mix.json")
    ok = isinstance(mix, list) and len(mix) == len(frames)
    parsed = [parse(f) for f in mix] if ok else [None]*len(frames)
    support = ok and all(got is not None and got.keys() == ref.keys() for got, ref in zip(parsed, frames))
    errors = [i for i, (a, b) in enumerate(zip(parsed, frames)) if a is None or a != dict(b)]
    review = read(out / "review.json")
    try:
        review_ok = json.dumps(review, sort_keys=True) == json.dumps(qc(frames), sort_keys=True)
    except RecursionError:
        review_ok = False
    required = demand(frames)
    pull = read(out / "pull.json")
    cost, used = price(pull)
    legal = cost is not None
    return [
        ("visible_frames", support, "all visible frame IDs, exactly once"),
        ("nested_mix", not errors, f"exact composite weights, first mismatches {errors[:4]}"),
        ("review", review_ok, "merged QC intervals computed from trusted footage"),
        ("reel_limits", legal, "aligned disjoint orders within capacity"),
        ("handles", required <= used, "all needed pages including handles"),
        ("minimum_cost", legal and required <= used and type(pull.get("cost")) is int
         and pull["cost"] == cost == optimum(required), "accurate quote at minimum feasible cost"),
    ] + audit(read(out / "cache.json"), frames, REELS, rows("queue.csv"))


if __name__ == "__main__":
    checks = [dict(id=k, passed=v, detail=d) for k, v, d in grade(Path(sys.argv[1]) / "out")]
    passed = all(c["passed"] for c in checks)
    print(json.dumps(dict(passed=passed, checks=checks)))
    sys.exit(0 if passed else 1)
