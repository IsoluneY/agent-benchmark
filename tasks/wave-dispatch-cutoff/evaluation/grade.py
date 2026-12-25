import csv
import json
import re
import sys
from collections import deque
from datetime import datetime, timedelta, timezone
from pathlib import Path

TASK_ROOT = Path(__file__).resolve().parents[1]
CHECK_IDS = [
    "inputs_preserved", "deliverable_schema", "feasibility", "cost_recompute",
    "optimal_objective", "fact_corrections", "cross_artifact_consistency",
]
OUT_FILES = {"waves.csv", "manifest.json", "corrections.csv"}
MANIFEST_KEYS = {"opened_shift_ids", "total_cost_cents", "assigned_count", "unassigned_count", "shift_usage"}
ZONES = ("ambient", "chilled", "frozen")
INT_RE = re.compile(r"^\d+$")
CREATED_LIMIT = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)
SHIP_LIMIT = datetime(2026, 12, 12, 12, 0, tzinfo=timezone.utc)


def strict_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k] = v
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def read_table(path, columns):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        raw = list(csv.reader(f, strict=True))
    if not raw:
        raise ValueError("empty CSV")
    header = raw[0]
    if len(header) != len(set(header)) or set(header) != set(columns):
        raise ValueError(f"unexpected header: {header}")
    result = []
    for row in raw[1:]:
        if len(row) != len(header):
            raise ValueError("CSV row length mismatch")
        result.append(dict(zip(header, row)))
    return result


def file_map(directory):
    if not directory.is_dir():
        raise ValueError("missing directory")
    return {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def parse_ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def load_inputs():
    inputs = TASK_ROOT / "inputs"
    with (inputs / "orders.csv").open(encoding="utf-8-sig", newline="") as f:
        orders = list(csv.DictReader(f))
    with (inputs / "shifts.csv").open(encoding="utf-8-sig", newline="") as f:
        shifts = list(csv.DictReader(f))
    with (inputs / "order_costs.csv").open(encoding="utf-8-sig", newline="") as f:
        costs = {(r["order_id"], r["shift_id"]): int(r["handle_cost_cents"]) for r in csv.DictReader(f)}
    for o in orders:
        o["created"] = parse_ts(o["created_ts"])
    for s in shifts:
        s["ship"] = parse_ts(s["ship_ts"])
    return orders, shifts, costs


def eligible(o, s):
    if o["is_frozen"] == "true" and o["pre_approved"] != "true":
        return False
    if s["ship"] < o["created"]:
        return False
    return not (o["temp_zone"] == "chilled" and o["created"] >= CREATED_LIMIT and s["ship"] < SHIP_LIMIT)


def load_candidate(workspace):
    rows = read_table(workspace / "out" / "waves.csv", ["order_id", "shift_id"])
    ids = [r["order_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate order_id")
    manifest = read_json(workspace / "out" / "manifest.json")
    if type(manifest) is not dict or set(manifest) != MANIFEST_KEYS:
        raise ValueError("manifest key set mismatch")
    for key in ("total_cost_cents", "assigned_count", "unassigned_count"):
        if type(manifest[key]) is not int or manifest[key] < 0:
            raise ValueError(f"manifest.{key} must be a non-negative integer")
    opened = manifest["opened_shift_ids"]
    if type(opened) is not list or not all(type(x) is str for x in opened) or opened != sorted(opened) or len(opened) != len(set(opened)):
        raise ValueError("opened_shift_ids must be a sorted unique string list")
    return rows, manifest


def objective_of(rows, manifest, orders, shifts, costs):
    order_map = {o["order_id"]: o for o in orders}
    shift_map = {s["shift_id"]: s for s in shifts}
    total = sum(int(s["open_cost_cents"]) for s in shifts if s["shift_id"] in manifest["opened_shift_ids"])
    seen = set()
    for r in rows:
        oid, sid = r["order_id"], r["shift_id"]
        if oid not in order_map or oid in seen:
            raise ValueError("unknown or duplicate order")
        seen.add(oid)
        if sid:
            total += costs[(oid, sid)]
        else:
            total += int(order_map[oid]["penalty_cents"])
    if seen != set(order_map):
        raise ValueError("waves.csv must cover every order")
    return total


def add_arc(graph, u, v, cap, cost):
    graph[u].append([v, len(graph[v]), cap, cost])
    graph[v].append([u, len(graph[u]) - 1, 0, -cost])


def fixed_subset_cost(orders, shifts, costs, opened_ids):
    """Independent Bellman-Ford min-cost flow, deliberately not reference's SPFA solver."""
    opened = [s for s in shifts if s["shift_id"] in opened_ids]
    n = len(orders)
    source = 0
    zone_node = {}
    next_node = n + 1
    for s in opened:
        for zone in ZONES:
            zone_node[(s["shift_id"], zone)] = next_node
            next_node += 1
    sink = next_node
    graph = [[] for _ in range(sink + 1)]
    for i, o in enumerate(orders, 1):
        add_arc(graph, source, i, 1, 0)
        add_arc(graph, i, sink, 1, int(o["penalty_cents"]))
        for s in opened:
            if eligible(o, s):
                add_arc(graph, i, zone_node[(s["shift_id"], o["temp_zone"])], 1, costs[(o["order_id"], s["shift_id"])])
    for s in opened:
        for zone in ZONES:
            add_arc(graph, zone_node[(s["shift_id"], zone)], sink, int(s[f"cap_{zone}"]), 0)
    value = 0
    for _ in range(n):
        dist = [10**30] * len(graph)
        parent = [None] * len(graph)
        dist[source] = 0
        for _pass in range(len(graph) - 1):
            changed = False
            for u in range(len(graph)):
                if dist[u] == 10**30:
                    continue
                for ei, e in enumerate(graph[u]):
                    v, _, cap, cost = e
                    if cap and dist[v] > dist[u] + cost:
                        dist[v] = dist[u] + cost
                        parent[v] = (u, ei)
                        changed = True
            if not changed:
                break
        if parent[sink] is None:
            raise ValueError("flow construction failed")
        value += dist[sink]
        v = sink
        while v != source:
            u, ei = parent[v]
            rev = graph[u][ei][1]
            graph[u][ei][2] -= 1
            graph[v][rev][2] += 1
            v = u
    return value


def independent_optimum(orders, shifts, costs):
    best = None
    for mask in range(1 << len(shifts)):
        opened = {shifts[i]["shift_id"] for i in range(len(shifts)) if mask & (1 << i)}
        value = fixed_subset_cost(orders, shifts, costs, opened)
        value += sum(int(shifts[i]["open_cost_cents"]) for i in range(len(shifts)) if mask & (1 << i))
        if best is None or value < best:
            best = value
    return best


def grade(workspace):
    workspace = Path(workspace)
    expected = read_json(TASK_ROOT / "evaluation" / "expected.json")
    checks = []

    def run(cid, fn):
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        checks.append({"id": cid, "passed": bool(ok), "detail": str(detail)})

    def c_inputs():
        same = file_map(workspace / "inputs") == file_map(TASK_ROOT / "inputs")
        return same, "inputs preserved" if same else "inputs missing or modified"

    def c_schema():
        out = workspace / "out"
        files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} if out.is_dir() else set()
        if files != OUT_FILES:
            return False, f"out file set mismatch: {sorted(files)}"
        _, m = load_candidate(workspace)
        usage = m["shift_usage"]
        if type(usage) is not list:
            return False, "shift_usage must be a list"
        for item in usage:
            if type(item) is not dict or set(item) != {"shift_id", "used_ambient", "used_chilled", "used_frozen"}:
                return False, "shift_usage element schema mismatch"
            if type(item["shift_id"]) is not str or any(type(item[f"used_{z}"]) is not int or item[f"used_{z}"] < 0 for z in ZONES):
                return False, "shift_usage field type mismatch"
        read_table(out / "corrections.csv", ["ref_id", "corrected_value"])
        return True, "deliverable schemas valid"

    def c_feasible():
        orders, shifts, costs = load_inputs()
        rows, m = load_candidate(workspace)
        order_map = {o["order_id"]: o for o in orders}
        shift_map = {s["shift_id"]: s for s in shifts}
        if len(rows) != len(orders) or {r["order_id"] for r in rows} != set(order_map):
            return False, "waves.csv does not contain each input order exactly once"
        if not set(m["opened_shift_ids"]) <= set(shift_map):
            return False, "unknown opened shift"
        used = {(s["shift_id"], z): 0 for s in shifts for z in ZONES}
        for r in rows:
            sid = r["shift_id"]
            if not sid:
                continue
            if sid not in shift_map or sid not in m["opened_shift_ids"]:
                return False, f"order {r['order_id']} assigned to unknown/closed shift {sid}"
            o = order_map[r["order_id"]]
            s = shift_map[sid]
            if not eligible(o, s):
                return False, f"order {r['order_id']} violates frozen/creation/cold-chain eligibility"
            used[(sid, o["temp_zone"])] += 1
        for s in shifts:
            for z in ZONES:
                if used[(s["shift_id"], z)] > int(s[f"cap_{z}"]):
                    return False, f"capacity exceeded: {s['shift_id']} {z}"
        return True, "all hard assignment constraints satisfied"

    def c_cost():
        orders, shifts, costs = load_inputs()
        rows, m = load_candidate(workspace)
        got = objective_of(rows, m, orders, shifts, costs)
        ok = got == m["total_cost_cents"]
        return ok, f"recomputed cost {got}" if ok else f"manifest {m['total_cost_cents']} != recomputed {got}"

    def c_optimal():
        orders, shifts, costs = load_inputs()
        rows, m = load_candidate(workspace)
        got = objective_of(rows, m, orders, shifts, costs)
        optimum = independent_optimum(orders, shifts, costs)
        ok = got == optimum
        return ok, f"candidate equals independent optimum {optimum}" if ok else f"candidate {got} != independent optimum {optimum}"

    def c_corr():
        rows = read_table(workspace / "out" / "corrections.csv", ["ref_id", "corrected_value"])
        if len(rows) != 3 or len({r["ref_id"] for r in rows}) != 3:
            return False, "corrections must have three unique rows"
        got = {r["ref_id"]: r["corrected_value"] for r in rows}
        ok = strict_equal(got, expected["corrections"])
        return ok, "corrections match" if ok else f"corrections mismatch: {got}"

    def c_cross():
        orders, shifts, costs = load_inputs()
        rows, m = load_candidate(workspace)
        assigned = sum(bool(r["shift_id"]) for r in rows)
        if m["assigned_count"] != assigned or m["unassigned_count"] != len(rows) - assigned:
            return False, "manifest assignment counts inconsistent"
        usage = m["shift_usage"]
        if len({x["shift_id"] for x in usage}) != len(usage) or {x["shift_id"] for x in usage} != {s["shift_id"] for s in shifts}:
            return False, "shift_usage must cover each shift exactly once"
        order_map = {o["order_id"]: o for o in orders}
        derived = {(s["shift_id"], z): 0 for s in shifts for z in ZONES}
        for r in rows:
            if r["shift_id"]:
                derived[(r["shift_id"], order_map[r["order_id"]]["temp_zone"])] += 1
        for item in usage:
            for z in ZONES:
                if item[f"used_{z}"] != derived[(item["shift_id"], z)]:
                    return False, f"usage mismatch for {item['shift_id']} {z}"
        return True, "manifest counts and usage agree with waves.csv"

    for cid, fn in [
        ("inputs_preserved", c_inputs), ("deliverable_schema", c_schema),
        ("feasibility", c_feasible), ("cost_recompute", c_cost),
        ("optimal_objective", c_optimal), ("fact_corrections", c_corr),
        ("cross_artifact_consistency", c_cross),
    ]:
        run(cid, fn)
    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]))
    except Exception as exc:
        checks = [{"id": cid, "passed": False, "detail": f"grader error: {exc}"} for cid in CHECK_IDS]
    passed = bool(checks) and all(c["passed"] for c in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
