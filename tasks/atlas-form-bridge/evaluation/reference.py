"""Infer a named deterministic transition table by enforcing consistency on a shared trie."""
import csv
import json
import sys
from pathlib import Path

EVENTS = "EVUS"


def bits(mask):
    while mask:
        low = mask & -mask
        yield low.bit_length()-1
        mask ^= low


def infer(labels, evidence):
    n = len(labels)
    full = (1 << n)-1
    outputs = {label: sum(1 << i for i, actual in enumerate(labels) if label == actual)
               for label in set(labels)}
    initial = [1 << state for state in range(n)]
    child = {}
    for start, word, label in evidence:
        node = start
        for symbol in word:
            edge = (node, EVENTS.index(symbol))
            if edge not in child:
                child[edge] = len(initial)
                initial.append(full)
            node = child[edge]
        initial[node] &= outputs[label]
    edges = [(src, action, dst) for (src, action), dst in child.items()]

    def search(pools, domain):
        while True:
            changed = False
            for src, a, dst in edges:
                before = pools[src]
                after = pools[dst]
                allowed = reach = 0
                for s in bits(before):
                    following = domain[4*s+a] & after
                    if following:
                        allowed |= 1 << s
                        reach |= following
                if not allowed:
                    return
                if allowed != before or reach != after:
                    pools[src], pools[dst] = allowed, reach
                    changed = True
                if allowed.bit_count() == 1:
                    j = 4*(allowed.bit_length()-1) + a
                    if domain[j] != reach:
                        domain[j] = reach
                        changed = True
            if not changed:
                break
        choices = [(mask.bit_count(), j) for j, mask in enumerate(domain) if mask.bit_count() > 1]
        if not choices:
            yield tuple(mask.bit_length()-1 for mask in domain)
            return
        _, slot = min(choices)
        for v in bits(domain[slot]):
            copy = domain.copy()
            copy[slot] = 1 << v
            yield from search(pools.copy(), copy)

    yield from search(initial, [full]*(4*n))


def plan(signatures, probes, loads):
    from itertools import combinations
    from functools import lru_cache

    @lru_cache(None)
    def seconds(mask):
        chosen = [probes[i] for i in bits(mask)]
        return sum(p[3] for p in chosen) + sum(loads[i] for i in {p[1] for p in chosen})

    differences = {(i, j): sum(1 << k for k, (x, y) in enumerate(zip(signatures[i], signatures[j])) if x != y)
                   for i, j in combinations(range(len(signatures)), 2)}

    def complete(prefix, cohort, redundancy):
        masks = {differences[i, j] & ~prefix for i, j in combinations(cohort, 2)}
        constraints = []
        for mask in sorted(masks, key=int.bit_count):
            if mask.bit_count() < redundancy:
                return float("inf"), 0
            if not any(mask & c == c for c in constraints):
                constraints.append(mask)
        best = float("inf"), 0
        seen = set()

        def search(selected):
            nonlocal best
            if selected in seen:
                return
            seen.add(selected)
            cost = seconds(selected)
            if cost >= best[0]:
                return
            for group in constraints:
                missing = redundancy - (group & selected).bit_count()
                if missing > 0:
                    for batch in combinations(bits(group & ~selected), missing):
                        search(selected | sum(1 << i for i in batch))
                    return
            best = cost, selected & ~prefix

        search(prefix)
        return best

    champion = (float("inf"), float("inf"))
    chosen = None
    fast = [i for i, record in enumerate(probes) if record[3] <= 11]
    for a, b in combinations(fast, 2):
        prefix = (1 << a) | (1 << b)
        groups = {}
        for i, lamps in enumerate(signatures):
            x, y = lamps[a], lamps[b]
            for outcome in [(x, y), (None, y), (x, None)]:
                groups.setdefault(outcome, []).append(i)
        worst = normal = 0
        branches = []
        for reading, cohort in groups.items():
            cost, mask = complete(prefix, cohort, 1 if None in reading else 2)
            if cost > champion[0] or cost == float("inf"):
                break
            worst = max(worst, cost)
            if None not in reading:
                normal += cost * len(cohort)
            branches.append(dict(seen=list(reading), tests=[probes[i][0] for i in bits(mask)],
                                 seconds=cost))
        else:
            if (worst, normal) < champion:
                champion = worst, normal
                chosen = dict(first=[probes[a][0], probes[b][0]], branches=branches,
                              worst=worst, normal_sum=normal)
    return chosen


def solve(root):
    def records(name):
        with (root / "inputs" / name).open(encoding="utf-8") as file:
            return list(csv.reader(file))[1:]

    states = records("states.csv")
    labels = [int(a) for _, a, _ in states]
    loads = [int(t) for _, _, t in states]
    evidence = [(int(s), w, int(a)) for s, w, a in records("archive.csv")]
    probes = [(key, int(s), w, int(t)) for key, s, w, t in records("probes.csv")]
    models = list(infer(labels, evidence))

    def lamp(table, pos, word):
        for symbol in word:
            pos = table[4*pos + EVENTS.index(symbol)]
        return labels[pos]

    signatures = [[lamp(m, s, w) for _, s, w, _ in probes] for m in models]
    result = plan(signatures, probes, loads)
    result["tables"] = [{"next": [model[i:i+4] for i in range(0, len(model), 4)],
                         "lamps": signature} for model, signature in zip(models, signatures)]
    result["count"] = len(models)
    return result


def write(root, result):
    (root / "out").mkdir(exist_ok=True)
    (root / "out/bridge.json").write_text(json.dumps(result)+"\n", encoding="utf-8")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    write(root, solve(root))
