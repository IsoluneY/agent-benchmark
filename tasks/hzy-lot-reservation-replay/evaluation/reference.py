"""从题目输入重新计算交付。"""

from pathlib import Path
import json
import sys

workspace = Path(sys.argv[1])
def solve_inventory(inputs):
    policy = inputs["policy.json"]
    journal = inputs["journal.json"]
    lots = {}
    open_picks = {}
    event_status = {}
    for record in sorted(journal, key=lambda row: (row["tick"], row["seq"])):
        eid, kind, *args = record["event"]
        if eid in event_status:
            continue
        tick = record["tick"]
        if kind == "receive":
            lot, sku, day, quantity = args
            lots[lot] = [sku, day, quantity, False]
            status = "received"
        elif kind == "hold":
            lots[args[0]][3] = args[1]
            status = "held" if args[1] else "released"
        elif kind == "cancel":
            order, = args
            pick = open_picks.get(order)
            status = "no_open_pick"
            if pick and pick["active"]:
                for lot, quantity in pick["allocations"].items():
                    lots[lot][2] += quantity
                pick["active"] = False
                status = "cancelled"
        else:
            order, sku, quantity, required = args
            candidates = sorted(
                (lot for lot, entry in lots.items() if entry[0] == sku
                 and entry[1] >= max(tick + policy[sku], required)
                 and not entry[3] and entry[2] > 0),
                key=lambda lot: (lots[lot][1], lot),
            )
            if sum(lots[lot][2] for lot in candidates) < quantity:
                status = "insufficient"
            else:
                pick = {"active": True, "allocations": {}}
                open_picks[order] = pick
                remaining = quantity
                for lot in candidates:
                    units = min(remaining, lots[lot][2])
                    pick["allocations"][lot] = units
                    lots[lot][2] -= units
                    remaining -= units
                    if not remaining:
                        break
                status = "picked"
        event_status[eid] = status
    return {
        "event_status": event_status,
        "picks": open_picks,
        "ending_lots": {lot: {"available": entry[2], "held": entry[3]} for lot, entry in lots.items()},
    }

inputs = {p.name: json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json"
          else p.read_text(encoding="utf-8") for p in (workspace / "inputs").iterdir()}
report = solve_inventory(inputs)
output = workspace / "out"
output.mkdir(exist_ok=True)
(output / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
