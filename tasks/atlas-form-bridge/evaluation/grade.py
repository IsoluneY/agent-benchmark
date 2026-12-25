"""Replay every proposed machine. Test erasures by removing each readout column in turn."""
import csv
import json
import sys
from pathlib import Path

INPUT = Path(__file__).resolve().parents[1] / "inputs"
# Independently enumerated constants for revision 1. No particular table order or plan is pinned.
COUNT, MIN_SECONDS = 80, 245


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


def grade(data):
    configs, selected = data.get("tables"), data.get("tests")
    legal = (isinstance(selected, list) and all(isinstance(key, str) and key in PROBES for key in selected)
             and len(set(selected)) == len(selected))
    cost = None
    if legal:
        cost = sum(int(PROBES[key]["seconds"]) for key in selected)
        cost += sum(int(STATES[i]["load_seconds"]) for i in {int(PROBES[key]["start"]) for key in selected})
    exact = legal and type(data.get("seconds")) is int and data["seconds"] == cost
    shaped = (isinstance(configs, list) and bool(configs)
              and all(isinstance(c, dict) and valid(c.get("next")) for c in configs))
    distinct = shaped and len(configs) == len({tuple(map(tuple, c["next"])) for c in configs})
    replay = shaped and all(simulate(c["next"], row) == int(row["lamp"]) for c in configs for row in ARCHIVE)
    full = (distinct and replay and len(configs) == COUNT and type(data.get("count")) is int
            and data["count"] == COUNT)
    readings = []
    predictions = legal and shaped
    if predictions:
        for c in configs:
            lights = tuple(simulate(c["next"], PROBES[key]) for key in selected)
            readings.append(lights)
            lamps = c.get("lamps")
            predictions &= (isinstance(lamps, list) and all(type(v) is int for v in lamps)
                            and tuple(lamps) == lights)
    separate = full and legal and len(set(readings)) == COUNT
    robust = separate and all(len({row[:i]+row[i+1:] for row in readings}) == COUNT
                              for i in range(len(selected)))
    return [
        ("transitions", distinct, "well-formed different named transition tables"),
        ("evidence", replay, "each table explains all archived trials"),
        ("exhaustive", full, "all compatible tables and accurate count"),
        ("probe_cost", exact, "catalog IDs, no repeats, shared load cost"),
        ("codebook", predictions, "final lamps for independently restored trials"),
        ("identification", separate, "unique full readouts across the full family"),
        ("one_erasure", robust, "still unique after deletion of any column"),
        ("time", exact and cost == MIN_SECONDS, "meets the optimal test time"),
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
