import csv
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

CORRECTIONS = [
    ("N-01", "3600"),
    ("N-02", "1800"),
    ("N-03", "2026-12-12T10:00:00Z"),
]
PRIORITY_RANK = {"medical": 3, "urgent": 2, "normal": 1}
BJ_TZ = timezone(timedelta(hours=8))
CREATED_LIMIT_EPOCH = int(datetime(2026, 12, 12, 18, 0, 0, tzinfo=BJ_TZ).timestamp())
SHIP_LIMIT_EPOCH = int(datetime(2026, 12, 12, 20, 0, 0, tzinfo=BJ_TZ).timestamp())


def parse_epoch(ts):
    return int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp())


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def package_group_of(row, merge_cold=False):
    if row["temp_zone"] == "ambient" or merge_cold:
        return f"PG-{row['customer_id']}-{row['address_id']}"
    return f"PG-{row['order_id']}"


def solve(workspace, merge_cold=False, b2_priority=False, created_limit_epoch=CREATED_LIMIT_EPOCH):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    with (inputs / "orders.csv").open(encoding="utf-8-sig", newline="") as f:
        orders = list(csv.DictReader(f))
    with (inputs / "shifts.csv").open(encoding="utf-8-sig", newline="") as f:
        shifts = list(csv.DictReader(f))

    shift_objs = []
    for s in shifts:
        caps = {"ambient": int(s["cap_ambient"]), "chilled": int(s["cap_chilled"]), "frozen": int(s["cap_frozen"])}
        shift_objs.append({
            "shift_id": s["shift_id"],
            "ship_epoch": parse_epoch(s["ship_ts"]),
            "caps": caps,
            "remaining": dict(caps),
        })
    shift_objs.sort(key=lambda s: (s["ship_epoch"], s["shift_id"]))

    unassigned = {}
    eligible = []
    for o in orders:
        if o["is_frozen"] == "true" and o["pre_approved"] != "true":
            unassigned[o["order_id"]] = "frozen"
            continue
        created_ep = parse_epoch(o["created_ts"])
        if b2_priority:
            key = (-PRIORITY_RANK[o["priority"]], 0 if o["carrier_route"] == "B2" else 1, created_ep, o["order_id"])
        else:
            key = (-PRIORITY_RANK[o["priority"]], created_ep, o["order_id"])
        eligible.append((key, o, created_ep))
    eligible.sort(key=lambda item: item[0])

    waves = []
    for _, o, created_ep in eligible:
        tz = o["temp_zone"]
        assigned_shift = None
        for sh in shift_objs:
            if sh["remaining"][tz] < 1:
                continue
            if tz == "chilled" and created_ep >= created_limit_epoch:
                if sh["ship_epoch"] < SHIP_LIMIT_EPOCH:
                    continue
            assigned_shift = sh
            break
        if assigned_shift is None:
            unassigned[o["order_id"]] = "no_capacity"
        else:
            assigned_shift["remaining"][tz] -= 1
            waves.append([o["order_id"], package_group_of(o, merge_cold), assigned_shift["shift_id"]])

    waves.sort(key=lambda r: r[0])
    un_rows = sorted(([oid, reason] for oid, reason in unassigned.items()), key=lambda r: r[0])

    shift_usage = []
    for sh in sorted(shift_objs, key=lambda s: s["shift_id"]):
        item = {"shift_id": sh["shift_id"]}
        for zone in ("ambient", "chilled", "frozen"):
            used = sh["caps"][zone] - sh["remaining"][zone]
            item[f"used_{zone}"] = used
            item[f"remaining_{zone}"] = sh["remaining"][zone]
        shift_usage.append(item)

    manifest = {
        "shift_usage": shift_usage,
        "assigned_count": len(waves),
        "unassigned_count": len(un_rows),
        "unassigned_by_reason": {
            "frozen": sum(1 for r in un_rows if r[1] == "frozen"),
            "no_capacity": sum(1 for r in un_rows if r[1] == "no_capacity"),
        },
    }

    write_csv(out / "waves.csv", ["order_id", "package_group", "shift_id"], waves)
    write_csv(out / "unassigned.csv", ["order_id", "reason"], un_rows)
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
