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
    from functools import cache
    from itertools import combinations, product

    @cache
    def seconds(mask):
        chosen = [probes[i] for i in bits(mask)]
        return sum(p[3] for p in chosen) + sum(loads[i] for i in {p[1] for p in chosen})

    delta = {(i, j): sum(1 << k for k, (x, y) in enumerate(zip(signatures[i], signatures[j])) if x != y)
             for i, j in combinations(range(len(signatures)), 2)}

    def reduce_sets(cuts):
        minimal = []
        for scope, demand in sorted(cuts, key=lambda x: (x[0].bit_count(), -x[1])):
            if not any((scope & p) == p and q >= demand for p, q in minimal):
                minimal.append((scope, demand))
        return minimal

    # Any two full rows must differ at least three times inside the installed library.
    base = reduce_sets({(m, 3) for m in delta.values()})
    seen = set()
    capacity = 19

    def libraries(mask):
        if mask in seen:
            return
        seen.add(mask)
        for scope, required in base:
            count = required - (mask & scope).bit_count()
            if count > 0:
                if mask.bit_count() + count > capacity:
                    return
                for batch in combinations(bits(scope & ~mask), count):
                    yield from libraries(mask | sum(1 << i for i in batch))
                return
        # On these inputs every feasible pack fills all slots.
        assert mask.bit_count() == capacity
        yield mask

    @cache
    def outcomes(a, b):
        groups = []
        for key in product(range(3), repeat=2):
            wrong = [(row[a] != key[0]) + (row[b] != key[1]) for row in signatures]
            cohort = [i for i, e in enumerate(wrong) if e <= 1]
            if not cohort:
                continue
            cuts = {(delta[i, j] & ~((1 << a) | (1 << b)), 3 - wrong[i] - wrong[j])
                    for i, j in combinations(cohort, 2)}
            groups.append((key, wrong.count(0), reduce_sets(cuts)))
        return groups

    def complete(first, pack, cuts):
        mandatory = first
        for scope, need in cuts:
            choices = scope & pack
            if choices.bit_count() == need:
                mandatory |= choices
        best = (seconds(pack), pack)

        def visit(mask):
            nonlocal best
            if seconds(mask) >= best[0]:
                return
            for scope, need in cuts:
                gap = need - (mask & scope).bit_count()
                if gap > 0:
                    for extra in combinations(bits(scope & pack & ~mask), gap):
                        visit(mask | sum(1 << i for i in extra))
                    return
            best = (seconds(mask), mask)

        visit(mandatory)
        return best

    fast = sum(1 << i for i, record in enumerate(probes) if record[3] <= 11)
    champion = (float("inf"), float("inf"))
    answer = None
    for pack in sorted(libraries(0), key=seconds):
        for a, b in combinations(bits(pack & fast), 2):
            first = (1 << a) | (1 << b)
            worst = normal = 0
            branches = []
            for key, weight, cuts in outcomes(a, b):
                cost, mask = complete(first, pack, cuts)
                worst = max(worst, cost)
                normal += weight * cost
                if (worst, normal) >= champion:
                    break
                branches.append(dict(seen=list(key), tests=[probes[i][0] for i in bits(mask & ~first)],
                                     seconds=cost))
            else:
                champion = worst, normal
                answer = dict(first=[probes[a][0], probes[b][0]], branches=branches,
                              worst=worst, normal_sum=normal)
    return answer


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
