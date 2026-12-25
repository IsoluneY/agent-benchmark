"""Replay every proposed machine. Generate all reported tuples under any single substitution."""
import csv
import json
import sys
from pathlib import Path

INPUT = Path(__file__).resolve().parents[1] / "inputs"
# Independently enumerated constants for revision 3. No particular table order or plan is pinned.
COUNT, TARGET = 80, (302, 22432)


def read_rows(name):
    with (INPUT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


STATES = {int(r["id"]): r for r in read_rows("states.csv")}
ARCHIVE = read_rows("archive.csv")
PROBES = {r["id"]: r for r in read_rows("probes.csv")}


def unique(pairs):
    if len(pairs) != len(dict(pairs)):
        raise ValueError
    return dict(pairs)


def simulate(table, trial):
    state = int(trial["start"])
    for letter in trial["keys"]:
        state = table[state][{"E": 0, "V": 1, "U": 2, "S": 3}[letter]]
    return int(STATES[state]["lamp"])


def valid(table):
    return (isinstance(table, list) and len(table) == 16
            and all(isinstance(row, list) and len(row) == 4
                    and all(type(t) is int and t in STATES for t in row) for row in table))


def catalog(items):
    return (isinstance(items, list) and all(type(p) is str and p in PROBES for p in items)
            and len(set(items)) == len(items))


def price(probes):
    starts = {int(PROBES[p]["start"]) for p in probes}
    return (sum(int(PROBES[p]["seconds"]) for p in probes)
            + sum(int(STATES[s]["load_seconds"]) for s in starts))


def card_index(branches, first):
    if not isinstance(branches, list):
        return None
    cards = {}
    for card in branches:
        if not isinstance(card, dict):
            return None
        seen = card.get("seen")
        scripts = card.get("tests")
        if (not isinstance(seen, list) or len(seen) != 2
                or any(type(v) is not int or v not in (0, 1, 2) for v in seen)
                or tuple(seen) in cards or not catalog(scripts) or set(first).intersection(scripts)):
            return None
        cards[tuple(seen)] = card
    return cards


def grade(data):
    configs, first = data.get("tables"), data.get("first")
    shaped = (isinstance(configs, list) and 0 < len(configs) <= COUNT
              and all(isinstance(c, dict) and valid(c.get("next")) for c in configs))
    distinct = shaped and len(configs) == len({tuple(map(tuple, c["next"])) for c in configs})
    replay = shaped and all(simulate(c["next"], row) == int(row["lamp"]) for c in configs for row in ARCHIVE)
    full = (distinct and replay and len(configs) == COUNT and type(data.get("count")) is int
            and data["count"] == COUNT)
    predictions = shaped
    readings = []
    if shaped:
        for c in configs:
            lights = {key: simulate(c["next"], row) for key, row in PROBES.items()}
            readings.append(lights)
            lamps = c.get("lamps")
            predictions &= (isinstance(lamps, list) and all(type(v) is int for v in lamps)
                            and lamps == list(lights.values()))

    legal = catalog(first) and len(first) == 2 and all(int(PROBES[p]["seconds"]) <= 11 for p in first)
    cards = card_index(data.get("branches"), first) if legal else None
    coverage = full and cards is not None
    groups = {}
    if coverage:
        for i, signals in enumerate(readings):
            x, y = (signals[p] for p in first)
            groups.setdefault((x, y), []).append((i, True))
            for value in range(3):
                if value != x:
                    groups.setdefault((value, y), []).append((i, False))
                if value != y:
                    groups.setdefault((x, value), []).append((i, False))
        coverage = cards.keys() == groups.keys()

    separate = robust = accurate = coverage
    installed = set(first) if legal else set()
    worst = normal = 0
    if coverage:
        for observed, members in groups.items():
            card = cards[observed]
            scripts = card["tests"]
            installed.update(scripts)
            elapsed = price(first + scripts)
            worst = max(worst, elapsed)
            accurate &= type(card.get("seconds")) is int and card["seconds"] == elapsed
            clean = set()
            decoded = {}
            for i, intact in members:
                row = tuple(readings[i][p] for p in scripts)
                possibilities = [row]
                if intact:
                    normal += elapsed
                    separate &= row not in clean
                    clean.add(row)
                    for j, color in enumerate(row):
                        for replacement in range(3):
                            if replacement != color:
                                possibilities.append(row[:j] + (replacement,) + row[j + 1:])
                for seen in possibilities:
                    if decoded.setdefault(seen, i) != i:
                        robust = False
    accurate &= (type(data.get("worst")) is int and type(data.get("normal_sum")) is int
                 and (worst, normal) == (data["worst"], data["normal_sum"]))
    return [
        ("transitions", distinct, "well-formed different named transition tables"),
        ("evidence", replay, "each table explains all archived trials"),
        ("exhaustive", full, "all compatible tables and accurate count"),
        ("codebook", predictions, "predictions for all scripts in catalog order"),
        ("branching", coverage, "legal first pair, all reachable observations and no repeated probes"),
        ("library", coverage and len(installed) <= 19, "at most 19 distinct scripts installed across both rounds and all branches"),
        ("identification", separate, "correct identification on clean runs"),
        ("wrong_readout", robust and separate, "distinguish all tables after one unflagged wrong color in either round"),
        ("accounting", accurate, "costs include shared loading across both batches"),
        ("time", accurate and (worst, normal) == TARGET, "match both optimal time figures"),
    ]


if __name__ == "__main__":
    try:
        data = json.loads((Path(sys.argv[1]) / "out/bridge.json").read_text(encoding="utf-8-sig"),
                          object_pairs_hook=unique)
    except (ValueError, OSError, RecursionError):
        data = None
    checks = [dict(id=k, passed=p, detail=d) for k, p, d in grade(data if isinstance(data, dict) else {})]
    passed = all(c["passed"] for c in checks)
    print(json.dumps(dict(passed=passed, checks=checks)))
    sys.exit(0 if passed else 1)
