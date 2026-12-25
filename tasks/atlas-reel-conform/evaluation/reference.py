"""Render tracks bottom-up with exact fractions. Pack a prefix of required pages at a time."""
import csv
import json
import sys
from collections import defaultdict
from fractions import Fraction
from functools import cache
from itertools import groupby
from pathlib import Path

from staging import allocate


def read(root, name):
    with (root / "inputs" / name).open(encoding="utf-8") as file:
        return list(csv.reader(file))[1:]


def solve(root):
    cuts = json.loads((root / "inputs/cut.json").read_text(encoding="utf-8"))
    reels = {name: tuple(map(int, fields)) for name, *fields in read(root, "reels.csv")}

    @cache
    def render(name, t):
        if name in reels:
            return {(name, t): Fraction(1)} if 0 <= t < reels[name][0] else {}
        if not 0 <= t < cuts[name]["length"]:
            return {}
        image = {}
        for source, start, end, base, p, q, a, b in cuts[name]["layers"]:
            if start <= t < end:
                i = t - start
                layer = render(source, base + i * p // q)
                opacity = (a + Fraction(i * (b - a), end - start - 1)) / 100
                transmit = 1 - opacity * sum(layer.values())
                image = {key: image.get(key, 0)*transmit + opacity*layer.get(key, 0)
                         for key in image.keys() | layer.keys()}
        return {k: v for k, v in image.items() if v}

    frames = [render("master", i) for i in range(cuts["master"]["length"])]
    mix = [[[name, t, v.numerator, v.denominator] for (name, t), v in sorted(frame.items())]
           for frame in frames]
    flagged = defaultdict(set)
    for key, name, start, stop in read(root, "flags.csv"):
        flagged[key].update((name, t) for t in range(int(start), int(stop)))
    review = {}
    for key, affected in flagged.items():
        hits = [i for i, frame in enumerate(frames)
                if 4 * sum(frame.get(k, 0) for k in affected) >= 1]
        spans = []
        for _, group in groupby(enumerate(hits), key=lambda item: item[0] - item[1]):
            indices = [t for _, t in group]
            spans.append([indices[0], indices[-1] + 1])
        review[key] = spans

    orders, total = [], 0
    for name, (count, handle, page, limit, setup, rate) in reels.items():
        pages = sorted({f // page for frame in frames for source, t in frame if source == name
                        for f in range(max(0, t-handle), min(count, t+handle+1))})
        best = [(0, [])]
        for j, right in enumerate(pages):
            best.append(min((best[i][0]+setup+rate*(right-left+1),
                             best[i][1]+[[name, left*page, (right+1)*page]])
                            for i, left in enumerate(pages[:j+1]) if right-left < limit))
        total += best[-1][0]
        orders.extend(best[-1][1])
    cache_plan = allocate(frames, reels, read(root, "queue.csv"))
    return {"cache": cache_plan, "mix": mix, "review": review, "pull": {"orders": orders, "cost": total}}


def write(root, data):
    (root / "out").mkdir(exist_ok=True)
    for name, value in data.items():
        (root / "out" / (name + ".json")).write_text(json.dumps(value)+"\n", encoding="utf-8")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    write(root, solve(root))
