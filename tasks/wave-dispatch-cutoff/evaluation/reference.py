import csv
import json
import sys
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

CORRECTIONS = [("N-01", "3600"), ("N-02", "1800"), ("N-03", "2026-12-12T10:00:00Z")]
BJ_TZ = timezone(timedelta(hours=8))
CREATED_LIMIT = datetime(2026, 12, 12, 18, 0, tzinfo=BJ_TZ)
SHIP_LIMIT = datetime(2026, 12, 12, 20, 0, tzinfo=BJ_TZ)
ZONES = ("ambient", "chilled", "frozen")


def parse_ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def load_data(workspace):
    inputs = Path(workspace) / "inputs"
    with (inputs / "orders.csv").open(encoding="utf-8-sig", newline="") as f:
        orders = list(csv.DictReader(f))
    with (inputs / "shifts.csv").open(encoding="utf-8-sig", newline="") as f:
        shifts = list(csv.DictReader(f))
    with (inputs / "order_costs.csv").open(encoding="utf-8-sig", newline="") as f:
        costs = {(r["order_id"], r["shift_id"]): int(r["handle_cost_cents"]) for r in csv.DictReader(f)}
    for o in orders:
        o["created"] = parse_ts(o["created_ts"])
        o["penalty"] = int(o["penalty_cents"])
    for s in shifts:
        s["ship"] = parse_ts(s["ship_ts"])
        s["open_cost"] = int(s["open_cost_cents"])
    return orders, shifts, costs


def eligible(order, shift):
    if order["is_frozen"] == "true" and order["pre_approved"] != "true":
        return False
    if shift["ship"] < order["created"]:
        return False
    if order["temp_zone"] == "chilled" and order["created"] >= CREATED_LIMIT and shift["ship"] < SHIP_LIMIT:
        return False
    return True


def add_edge(graph, u, v, cap, cost):
    graph[u].append([v, len(graph[v]), cap, cost])
    graph[v].append([u, len(graph[u]) - 1, 0, -cost])


def assignment_for_open(orders, shifts, costs, opened_ids):
    """Exact unit-capacity min-cost flow; unassigned orders use penalty arcs."""
    opened = [s for s in shifts if s["shift_id"] in opened_ids]
    n = len(orders)
    source = 0
    order_base = 1
    zone_base = order_base + n
    zone_nodes = {}
    cursor = zone_base
    for s in opened:
        for zone in ZONES:
            zone_nodes[(s["shift_id"], zone)] = cursor
            cursor += 1
    sink = cursor
    graph = [[] for _ in range(sink + 1)]
    refs = {}
    for i, o in enumerate(orders):
        node = order_base + i
        add_edge(graph, source, node, 1, 0)
        add_edge(graph, node, sink, 1, o["penalty"])
        for s in opened:
            if eligible(o, s):
                znode = zone_nodes[(s["shift_id"], o["temp_zone"])]
                add_edge(graph, node, znode, 1, costs[(o["order_id"], s["shift_id"])])
                refs[(i, s["shift_id"])] = (node, len(graph[node]) - 1, znode)
    for s in opened:
        for zone in ZONES:
            add_edge(graph, zone_nodes[(s["shift_id"], zone)], sink, int(s[f"cap_{zone}"]), 0)

    total = 0
    for _ in range(n):
        dist = [10**30] * len(graph)
        prev = [None] * len(graph)
        in_queue = [False] * len(graph)
        dist[source] = 0
        queue = deque([source])
        in_queue[source] = True
        while queue:
            u = queue.popleft()
            in_queue[u] = False
            for ei, edge in enumerate(graph[u]):
                v, _, cap, cost = edge
                if cap and dist[v] > dist[u] + cost:
                    dist[v] = dist[u] + cost
                    prev[v] = (u, ei)
                    if not in_queue[v]:
                        queue.append(v)
                        in_queue[v] = True
        if prev[sink] is None:
            raise ValueError("no complete order/penalty flow")
        total += dist[sink]
        v = sink
        while v != source:
            u, ei = prev[v]
            edge = graph[u][ei]
            edge[2] -= 1
            graph[v][edge[1]][2] += 1
            v = u

    assignment = {}
    for i, o in enumerate(orders):
        assignment[o["order_id"]] = ""
        for s in opened:
            ref = refs.get((i, s["shift_id"]))
            if ref is not None:
                u, ei, _ = ref
                if graph[u][ei][2] == 0:
                    assignment[o["order_id"]] = s["shift_id"]
                    break
    return total, assignment


def optimize(orders, shifts, costs, forced_open=None):
    best = None
    masks = [sum(1 << i for i, s in enumerate(shifts) if s["shift_id"] in forced_open)] if forced_open is not None else range(1 << len(shifts))
    for mask in masks:
        opened_ids = {shifts[i]["shift_id"] for i in range(len(shifts)) if mask & (1 << i)}
        flow_cost, assignment = assignment_for_open(orders, shifts, costs, opened_ids)
        objective = flow_cost + sum(s["open_cost"] for s in shifts if s["shift_id"] in opened_ids)
        candidate = (objective, mask, assignment, opened_ids)
        if best is None or objective < best[0]:
            best = candidate
    return best


def solve(workspace, mode="optimal"):
    workspace = Path(workspace)
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)
    orders, shifts, costs = load_data(workspace)
    forced = None
    if mode == "open_all":
        forced = {s["shift_id"] for s in shifts}
    elif mode == "cheap_only":
        forced = {"SH-03"}
    objective, _, assignment, opened_ids = optimize(orders, shifts, costs, forced)
    shift_by_id = {s["shift_id"]: s for s in shifts}
    order_by_id = {o["order_id"]: o for o in orders}

    waves = [[oid, sid] for oid, sid in sorted(assignment.items())]
    usage = []
    for s in sorted(shifts, key=lambda x: x["shift_id"]):
        item = {"shift_id": s["shift_id"]}
        for zone in ZONES:
            item[f"used_{zone}"] = 0
        usage.append(item)
    usage_by_id = {x["shift_id"]: x for x in usage}
    for oid, sid in assignment.items():
        if sid:
            usage_by_id[sid][f"used_{order_by_id[oid]['temp_zone']}"] += 1
    manifest = {
        "opened_shift_ids": sorted(opened_ids),
        "total_cost_cents": objective,
        "assigned_count": sum(bool(sid) for sid in assignment.values()),
        "unassigned_count": sum(not sid for sid in assignment.values()),
        "shift_usage": usage,
    }
    write_csv(out / "waves.csv", ["order_id", "shift_id"], waves)
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
