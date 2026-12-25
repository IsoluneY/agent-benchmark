"""Independent lower-bound check for this fixed edition, via explicit product states.

Run with Python 3.12+. No reference or candidate file is required.
"""
import csv
import json
from pathlib import Path


INPUTS = Path(__file__).resolve().parents[1] / "inputs"
STATIONS = json.loads((INPUTS / "stations.json").read_text(encoding="utf-8"))
with (INPUTS / "keypad.csv").open(encoding="utf-8", newline="") as f:
    ROWS = {r["slot"] + "-" + r["field"]: r for r in csv.DictReader(f)
            if r["slot"] != "W1" and (r["slot"], r["field"]) != ("N2", "tour")}


def domain(station, cap):
    fields = [k for k in ROWS if k != station["host"]]

    def choose(prefix, w, e):
        if max(w, e) > cap:
            return
        if len(prefix) == len(fields):
            yield dict(zip(fields, prefix)), w + e
            return
        row = ROWS[fields[len(prefix)]]
        for i, key in enumerate(row["preferences"]):
            if key not in "svhq" + station["blocked"] + prefix:
                yield from choose(prefix + key, w + i * int(row["weekday"]), e + i * int(row["weekend"]))

    return list(choose("", 0, 0))


def check(cap):
    options = {s: domain(config, cap) for s, config in STATIONS.items()}
    adj = {}
    pending = set()
    for s, pages in options.items():
        for idx, (page, _) in enumerate(pages):
            pending.add((s, idx, frozenset(), 4))
            choices = adj[s, idx] = []
            for dest in STATIONS[s]["to"]:
                moves = []
                for j, (other, _) in enumerate(options[dest]):
                    delta = frozenset(k for k in page if k in other and page[k] != other[k])
                    if len(delta) > 3:
                        continue
                    moves.append((dest, j, delta))
                    for credit in range(1, 5):
                        pending.add((dest, j, delta, credit))
                choices.append(moves)
    # After n rounds, retain exactly the product states able to survive every n-step itinerary.
    counts = []
    while True:
        survivors = set()
        for state in pending:
            s, idx, locked, balance = state
            for moves in adj[s, idx]:
                for dest, j, delta in moves:
                    if len(delta) > balance or not locked.isdisjoint(delta):
                        continue
                    nxt = (dest, j, delta, min(4, balance + 1 - len(delta)))
                    if nxt in pending:
                        break
                else:
                    break
            else:
                survivors.add(state)
        totals = [options["desk"][i][1] for s, i, mask, b in survivors
                  if s == "desk" and not mask and b == 4]
        counts.append(len(totals))
        if not totals or survivors == pending:
            return counts, min(totals, default=None)
        pending = survivors


if __name__ == "__main__":
    print("365", check(365))
    print("366", check(366))
