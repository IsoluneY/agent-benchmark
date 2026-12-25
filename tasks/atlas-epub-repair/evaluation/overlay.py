"""Synchronize optimal per-reader alignments one new code point at a time."""
from collections import Counter, defaultdict
from functools import cache
from itertools import product
import json


def offsets(text):
    out = [0]
    for c in text:
        out.append(out[-1] + 1 + (ord(c) > 65535))
    return out


def reader(record, new):
    old = record['text']
    ink = [0] * len(old)
    for i, offset in enumerate(offsets(old)[:-1]):
        for start, stop, color in record['marks']:
            if start <= offset < stop:
                ink[i] |= color
    m, n = len(old), len(new)
    best = [[0] * (n+1) for _ in range(m+1)]
    for i in reversed(range(m)):
        for j in reversed(range(n)):
            best[i][j] = (1 + best[i+1][j+1] if old[i] == new[j]
                          else max(best[i+1][j], best[i][j+1]))

    @cache
    def moves(i, j):
        need = best[i][j]
        edges = []
        if best[i][j+1] == need:
            edges.append((0, i))
        for k in range(i, m):
            if best[k][j] < need:
                break
            if old[k] == new[j] and 1 + best[k+1][j+1] == need:
                edges.append((ink[k], k+1))
        return edges

    return best[0][0], moves


def report(records, new):
    (m, left), (n, right) = [reader(r, new) for r in records]
    colors = (1, 2, 4)
    start = frozenset({(0, 0)})
    # One transition per visible mask, even when several cursor pairs yield it.
    layers, states = [], {start}
    for j in range(len(new)):
        layer = {}
        for state in states:
            options = defaultdict(set)
            for a, b in state:
                for (x, u), (y, v) in product(left(a, j), right(b, j)):
                    options[x | y].add((u, v))
            layer[state] = [(mask, frozenset(dest)) for mask, dest in sorted(options.items())]
        layers.append(layer)
        states = {dest for row in layer.values() for _, dest in row}
    suffix = [{} for _ in new] + [dict.fromkeys(states, 1)]
    for j in reversed(range(len(new))):
        for state, row in layers[j].items():
            suffix[j][state] = sum(suffix[j+1][dest] for _, dest in row)
    total = suffix[0][start]
    coverage = []
    prefixes = {start: 1}
    for j, layer in enumerate(layers):
        following = Counter()
        row = [0, 0, 0]
        for state, count in prefixes.items():
            for mask, dest in layer[state]:
                following[dest] += count
                for i, bit in enumerate(colors):
                    if mask & bit:
                        row[i] += count * suffix[j+1][dest]
        prefixes = following
        coverage.append(row)
    limits = offsets(new)

    def select(rank):
        state = start
        intervals = {str(c): [] for c in colors}
        for j, layer in enumerate(layers):
            for mask, dest in layer[state]:
                size = suffix[j+1][dest]
                if rank < size:
                    state = dest
                    break
                rank -= size
            for c in colors:
                if mask & c:
                    spans = intervals[str(c)]
                    if spans and spans[-1][1] == limits[j]:
                        spans[-1][1] = limits[j+1]
                    else:
                        spans.append([limits[j], limits[j+1]])
        return intervals

    samples = [select(r) for r in (0, (total-1)//2, total-1)]
    return dict(matches=[m, n], variants=total, coverage=coverage, samples=samples)


def migrate(base, out, articles):
    def visible(node):
        yield node.text or ''
        for child in node:
            if child.get('{http://www.idpf.org/2007/ops}type') != 'noteref':
                yield from visible(child)
            yield child.tail or ''

    readers = json.loads((base/'readers.json').read_text(encoding='utf-8'))
    result = {}
    for key, devices in readers.items():
        paras = articles[key][1].findall('{http://www.w3.org/1999/xhtml}p')
        new = '\n'.join(''.join(visible(p)) for p in paras)
        result[key] = report(devices, new)
    (out/'highlights.json').write_text(json.dumps(result), encoding='utf-8')
