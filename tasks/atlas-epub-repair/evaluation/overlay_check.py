"""Independent overlay oracle. Edges encode masks from the LAST new code point back."""
import json
import xml.etree.ElementTree as ET
from collections import defaultdict
from functools import cache
from pathlib import Path


X = "{http://www.w3.org/1999/xhtml}"
TYPE = "{http://www.idpf.org/2007/ops}type"
BITS = (1, 2, 4)


def plaintext(node):
    parts = [node.text or ""]
    for child in node:
        if child.get(TYPE) != "noteref":
            parts.append(plaintext(child))
        parts.append(child.tail or "")
    return "".join(parts)


def cuts(text):
    offsets = [0]
    for char in text:
        offsets.append(offsets[-1] + (2 if ord(char) > 0xFFFF else 1))
    return offsets


def intervals(word, offsets):
    result = {}
    for bit in BITS:
        spans = result[str(bit)] = []
        for i, mask in enumerate(word):
            if mask & bit:
                if spans and spans[-1][1] == offsets[i]:
                    spans[-1][1] = offsets[i + 1]
                else:
                    spans.append([offsets[i], offsets[i + 1]])
    return result


def analyse(text, readers):
    # Node 0 accepts the empty word. Every other node is a sorted tuple of
    # (last mask, predecessor language). Reuse equal sublanguages globally.
    nodes = [()]
    ids = {(): 0}
    sizes = [1]

    def intern(edges):
        if edges not in ids:
            ids[edges] = len(nodes)
            nodes.append(edges)
            sizes.append(sum(sizes[p] for _, p in edges))
        return ids[edges]

    @cache
    def union(a, b):
        if a == b:
            return a
        result = dict(nodes[a])
        for mask, p in nodes[b]:
            result[mask] = union(result[mask], p) if mask in result else p
        return intern(tuple(sorted(result.items())))

    def single(source):
        old = source["text"]
        colors = [0] * len(old)
        index = {pos: i for i, pos in enumerate(cuts(old))}
        for a, b, color in source["marks"]:
            for i in range(index[a], index[b]):
                colors[i] |= color

        # Prefix DP tracks both the best match count and the language of
        # all maximizers, including skip/match ties on equal characters.
        row = [(0, 0)]
        for _ in text:
            row.append((0, intern(((0, row[-1][1]),))))
        for char, mask in zip(old, colors):
            nxt = [(0, 0)]
            for j, symbol in enumerate(text, 1):
                best = max(row[j][0], nxt[-1][0], row[j - 1][0] + (char == symbol))
                candidates = []
                if best == row[j][0]:
                    candidates.append(row[j][1])
                if best == nxt[-1][0]:
                    candidates.append(intern(((0, nxt[-1][1]),)))
                if char == symbol and best == row[j - 1][0] + 1:
                    candidates.append(intern(((mask, row[j - 1][1]),)))
                value = candidates[0]
                for other in candidates[1:]:
                    value = union(value, other)
                nxt.append((best, value))
            row = nxt
        return row[-1]

    @cache
    def overlay(a, b):
        if a == 0:
            return 0
        result = {}
        for x, p in nodes[a]:
            for y, q in nodes[b]:
                mask = x | y
                child = overlay(p, q)
                result[mask] = union(result[mask], child) if mask in result else child
        return intern(tuple(sorted(result.items())))

    (m, left), (n, right) = map(single, readers)
    root = overlay(left, right)
    variants = sizes[root]
    union.cache_clear()
    overlay.cache_clear()

    # The number of paths from the root to a node equals the number of
    # distinct right contexts. Each outgoing edge has sizes[child] completions.
    coverage = [[0, 0, 0] for _ in text]
    parents = defaultdict(list)
    ways = defaultdict(int, {root: 1})
    layer = {root}
    for i in range(len(text) - 1, -1, -1):
        preceding = set()
        for u in layer:
            for mask, v in nodes[u]:
                parents[v].append((mask, u))
                ways[v] += ways[u]
                preceding.add(v)
                for j, bit in enumerate(BITS):
                    if mask & bit:
                        coverage[i][j] += ways[u] * sizes[v]
        layer = preceding

    def select(rank):
        # Walk the edges backwards to rank in ordinary left-to-right order.
        # Given a chosen prefix and next mask, each parent occurs at most once.
        possible = [0]
        word = []
        for _ in text:
            choices = defaultdict(list)
            for child in possible:
                for label, parent in parents[child]:
                    choices[label].append(parent)
            for label in sorted(choices):
                count = sum(ways[parent] for parent in choices[label])
                if rank < count:
                    word.append(label)
                    possible = choices[label]
                    break
                rank -= count
        return intervals(word, cuts(text))

    return {"matches": [m, n], "variants": variants, "coverage": coverage,
            "samples": [select(k) for k in (0, (variants - 1) // 2, variants - 1)]}


def expected(inputs: Path):
    readers = json.loads((inputs / "readers.json").read_text(encoding="utf-8"))
    bodies = {}
    for path in (inputs / "draft/Text").glob("*.xhtml"):
        for article in ET.parse(path).iter(X + "article"):
            bodies[article.get("data-key")] = "\n".join(plaintext(p) for p in article.findall(X + "p"))
    return {key: analyse(bodies[key], devices) for key, devices in readers.items()}
