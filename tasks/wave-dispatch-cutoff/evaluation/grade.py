import csv
import json
import sys
from pathlib import Path

TASK_ROOT = Path(__file__).resolve().parents[1]
CHECK_IDS = [
    "inputs_preserved",
    "fact_corrections",
    "shift_assignment",
    "merge_scope",
    "unassigned_reasons",
    "manifest_shift_usage",
    "manifest_totals",
    "cross_artifact_consistency",
]
OUT_FILES = {"waves.csv", "unassigned.csv", "manifest.json", "corrections.csv"}
USAGE_KEYS = {
    "shift_id", "used_ambient", "used_chilled", "used_frozen",
    "remaining_ambient", "remaining_chilled", "remaining_frozen",
}
MANIFEST_KEYS = {"shift_usage", "assigned_count", "unassigned_count", "unassigned_by_reason"}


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


def read_table(path, columns):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, strict=True))
    if not rows:
        raise ValueError("empty CSV")
    header = rows[0]
    if len(header) != len(set(header)) or set(header) != set(columns):
        raise ValueError(f"unexpected header: {header}")
    result = []
    for r in rows[1:]:
        if len(r) != len(header):
            raise ValueError("row length mismatch")
        result.append(dict(zip(header, r)))
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def file_map(directory):
    if not directory.is_dir():
        raise ValueError("missing directory")
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file()
    }


def load_waves(workspace):
    rows = read_table(workspace / "out" / "waves.csv", ["order_id", "package_group", "shift_id"])
    ids = [r["order_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate order_id in waves.csv")
    return rows


def load_unassigned(workspace):
    rows = read_table(workspace / "out" / "unassigned.csv", ["order_id", "reason"])
    ids = [r["order_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate order_id in unassigned.csv")
    return rows


def sorted_usage(manifest):
    if not isinstance(manifest, dict) or "shift_usage" not in manifest:
        raise ValueError("manifest must be dict with shift_usage")
    su = manifest["shift_usage"]
    if not isinstance(su, list) or not all(isinstance(x, dict) and isinstance(x.get("shift_id"), str) for x in su):
        raise ValueError("invalid shift_usage")
    if len({x["shift_id"] for x in su}) != len(su):
        raise ValueError("duplicate shift_id in shift_usage")
    return sorted(su, key=lambda x: x["shift_id"])


def grade(workspace):
    workspace = Path(workspace)
    expected = json.loads((TASK_ROOT / "evaluation" / "expected.json").read_text(encoding="utf-8"))
    checks = []

    def run(cid, fn):
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"exception: {type(exc).__name__}: {exc}"
        checks.append({"id": cid, "passed": bool(ok), "detail": str(detail)})

    def c_inputs():
        same = file_map(workspace / "inputs") == file_map(TASK_ROOT / "inputs")
        return same, "inputs file set and bytes match" if same else "inputs missing or modified"

    def c_corr():
        rows = read_table(workspace / "out" / "corrections.csv", ["ref_id", "corrected_value"])
        got = {}
        for r in rows:
            if r["ref_id"] in got:
                return False, "duplicate ref_id"
            got[r["ref_id"]] = r["corrected_value"]
        ok = len(rows) == 3 and strict_equal(got, expected["corrections"])
        return ok, "corrections match" if ok else f"corrections mismatch: {got}"

    def c_shift():
        got = sorted(({"order_id": r["order_id"], "shift_id": r["shift_id"]} for r in load_waves(workspace)), key=lambda r: r["order_id"])
        exp = sorted(({"order_id": r["order_id"], "shift_id": r["shift_id"]} for r in expected["waves"]), key=lambda r: r["order_id"])
        ok = strict_equal(got, exp)
        return ok, "shift assignment matches" if ok else "shift assignment mismatch"

    def c_merge():
        got = sorted(({"order_id": r["order_id"], "package_group": r["package_group"]} for r in load_waves(workspace)), key=lambda r: r["order_id"])
        exp = sorted(({"order_id": r["order_id"], "package_group": r["package_group"]} for r in expected["waves"]), key=lambda r: r["order_id"])
        ok = strict_equal(got, exp)
        return ok, "package_group merge scope matches" if ok else "package_group merge scope mismatch"

    def c_unassigned():
        got = sorted(({"order_id": r["order_id"], "reason": r["reason"]} for r in load_unassigned(workspace)), key=lambda r: r["order_id"])
        exp = sorted(expected["unassigned"], key=lambda r: r["order_id"])
        ok = strict_equal(got, exp)
        return ok, "unassigned orders and reasons match" if ok else "unassigned orders or reasons mismatch"

    def c_usage():
        m = read_json(workspace / "out" / "manifest.json")
        got = sorted_usage(m)
        exp = sorted_usage(expected["manifest"])
        ok = strict_equal(got, exp)
        return ok, "shift_usage matches" if ok else "shift_usage mismatch"

    def c_mtotals():
        m = read_json(workspace / "out" / "manifest.json")
        if not isinstance(m, dict) or set(m.keys()) != MANIFEST_KEYS:
            return False, f"manifest top-level keys mismatch: {list(m.keys()) if isinstance(m, dict) else type(m)}"
        em = expected["manifest"]
        got = {k: m[k] for k in ("assigned_count", "unassigned_count", "unassigned_by_reason")}
        exp = {k: em[k] for k in ("assigned_count", "unassigned_count", "unassigned_by_reason")}
        ok = strict_equal(got, exp)
        return ok, "manifest totals match" if ok else "manifest totals mismatch"

    def c_cross():
        out = workspace / "out"
        actual_files = {p.name for p in out.iterdir() if p.is_file()} if out.is_dir() else set()
        if actual_files != OUT_FILES:
            return False, f"unexpected out file set: {sorted(actual_files)}"
        w = load_waves(workspace)
        u = load_unassigned(workspace)
        m = read_json(workspace / "out" / "manifest.json")
        if not strict_equal(m, expected["manifest"]):
            return False, "manifest.json differs from expected"
        # internal consistency against original input orders/shifts
        with (TASK_ROOT / "inputs" / "orders.csv").open(encoding="utf-8-sig", newline="") as f:
            orders = {r["order_id"]: r for r in csv.DictReader(f)}
        with (TASK_ROOT / "inputs" / "shifts.csv").open(encoding="utf-8-sig", newline="") as f:
            shifts = {r["shift_id"]: r for r in csv.DictReader(f)}
        w_ids = {r["order_id"] for r in w}
        u_ids = {r["order_id"] for r in u}
        if (w_ids & u_ids) or (w_ids | u_ids) != set(orders):
            return False, "waves and unassigned do not partition input orders"
        if m["assigned_count"] != len(w) or m["unassigned_count"] != len(u):
            return False, "manifest counts do not match CSV row counts"
        reason_counts = {"frozen": 0, "no_capacity": 0}
        for r in u:
            if r["reason"] not in reason_counts:
                return False, f"invalid unassigned reason: {r['reason']}"
            reason_counts[r["reason"]] += 1
        if m["unassigned_by_reason"] != reason_counts:
            return False, "unassigned_by_reason inconsistent with unassigned.csv"
        if {x["shift_id"] for x in sorted_usage(m)} != set(shifts):
            return False, "shift_usage shift_id set mismatch"
        used_counts = {sid: {"ambient": 0, "chilled": 0, "frozen": 0} for sid in shifts}
        for r in w:
            sid = r["shift_id"]
            if sid not in used_counts:
                return False, f"unknown shift_id {sid}"
            used_counts[sid][orders[r["order_id"]]["temp_zone"]] += 1
        for item in m["shift_usage"]:
            sid = item["shift_id"]
            for zone in ("ambient", "chilled", "frozen"):
                cap = int(shifts[sid][f"cap_{zone}"])
                if item[f"used_{zone}"] != used_counts[sid][zone] or item[f"remaining_{zone}"] != cap - used_counts[sid][zone]:
                    return False, f"capacity accounting mismatch for {sid} {zone}"
        return True, "all artifacts internally consistent and match expected aggregates"

    for cid, fn in [
        ("inputs_preserved", c_inputs),
        ("fact_corrections", c_corr),
        ("shift_assignment", c_shift),
        ("merge_scope", c_merge),
        ("unassigned_reasons", c_unassigned),
        ("manifest_shift_usage", c_usage),
        ("manifest_totals", c_mtotals),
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
