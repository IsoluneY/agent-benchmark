import csv
import json
import re
import sys
from pathlib import Path

TASK_ROOT = Path(__file__).resolve().parents[1]
CHECK_IDS = [
    "inputs_preserved",
    "fact_corrections",
    "session_partition",
    "last_touch_attribution",
    "billing_day",
    "account_summary",
    "summary_json",
    "cross_artifact_consistency",
]
OUT_FILES = {"sessions.csv", "account_summary.csv", "summary.json", "corrections.csv"}
INT_RE = re.compile(r"^\d+$")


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


def to_int(value):
    if not isinstance(value, str) or not INT_RE.fullmatch(value):
        raise ValueError(f"invalid non-negative integer: {value!r}")
    return int(value)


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


def load_candidate_tables(workspace):
    out = workspace / "out"
    sessions = read_table(out / "sessions.csv", ["session_id", "account_id", "start_utc", "end_utc", "touch_count", "attributed_channel", "billing_day"])
    accounts = read_table(out / "account_summary.csv", ["account_id", "session_count", "event_count"])
    summary = read_json(out / "summary.json")
    return sessions, accounts, summary


def project_sessions(rows):
    result = []
    for r in rows:
        result.append({
            "session_id": r["session_id"],
            "account_id": r["account_id"],
            "start_utc": r["start_utc"],
            "end_utc": r["end_utc"],
            "touch_count": to_int(r["touch_count"]),
        })
    ids = [r["session_id"] for r in result]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate session_id")
    return sorted(result, key=lambda r: r["session_id"])


def project_accounts(rows):
    result = []
    for r in rows:
        result.append({
            "account_id": r["account_id"],
            "session_count": to_int(r["session_count"]),
            "event_count": to_int(r["event_count"]),
        })
    ids = [r["account_id"] for r in result]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate account_id")
    return sorted(result, key=lambda r: r["account_id"])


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

    def c_part():
        got = project_sessions(load_candidate_tables(workspace)[0])
        exp = sorted((
            {k: r[k] for k in ("session_id", "account_id", "start_utc", "end_utc", "touch_count")}
            for r in expected["sessions"]
        ), key=lambda r: r["session_id"])
        ok = strict_equal(got, exp)
        return ok, "session boundaries/counts match" if ok else "session boundaries/counts mismatch"

    def c_channel():
        rows = load_candidate_tables(workspace)[0]
        got = sorted(({"session_id": r["session_id"], "attributed_channel": r["attributed_channel"]} for r in rows), key=lambda r: r["session_id"])
        ids = [r["session_id"] for r in got]
        if len(ids) != len(set(ids)):
            return False, "duplicate session_id"
        exp = sorted(({"session_id": r["session_id"], "attributed_channel": r["attributed_channel"]} for r in expected["sessions"]), key=lambda r: r["session_id"])
        ok = strict_equal(got, exp)
        return ok, "last-touch channel matches" if ok else "attributed_channel mismatch"

    def c_day():
        rows = load_candidate_tables(workspace)[0]
        got = sorted(({"session_id": r["session_id"], "billing_day": r["billing_day"]} for r in rows), key=lambda r: r["session_id"])
        ids = [r["session_id"] for r in got]
        if len(ids) != len(set(ids)):
            return False, "duplicate session_id"
        exp = sorted(({"session_id": r["session_id"], "billing_day": r["billing_day"]} for r in expected["sessions"]), key=lambda r: r["session_id"])
        ok = strict_equal(got, exp)
        return ok, "billing_day matches" if ok else "billing_day mismatch"

    def c_acc():
        got = project_accounts(load_candidate_tables(workspace)[1])
        exp = sorted(expected["account_summary"], key=lambda r: r["account_id"])
        ok = strict_equal(got, exp)
        return ok, "account summary matches" if ok else "account summary mismatch"

    def c_summary():
        got = load_candidate_tables(workspace)[2]
        ok = strict_equal(got, expected["summary"])
        return ok, "summary.json matches" if ok else "summary.json mismatch"

    def c_cross():
        out = workspace / "out"
        actual_files = {p.name for p in out.iterdir() if p.is_file()} if out.is_dir() else set()
        if actual_files != OUT_FILES:
            return False, f"unexpected out file set: {sorted(actual_files)}"
        s_rows, a_rows, summary = load_candidate_tables(workspace)
        if not strict_equal(summary, expected["summary"]) or not strict_equal(project_accounts(a_rows), sorted(expected["account_summary"], key=lambda r: r["account_id"])):
            return False, "account_summary or summary differs from expected"
        proj = project_sessions(s_rows)
        pa = project_accounts(a_rows)
        if not all(r["start_utc"] <= r["end_utc"] for r in proj):
            return False, "start_utc after end_utc"
        if len(proj) != summary["session_count"] or sum(r["touch_count"] for r in proj) != summary["total_events"]:
            return False, "session totals inconsistent with summary.json"
        if summary["max_session_events"] != max((r["touch_count"] for r in proj), default=0):
            return False, "max_session_events inconsistent"
        agg = {}
        for r in proj:
            cnt, ev = agg.get(r["account_id"], (0, 0))
            agg[r["account_id"]] = (cnt + 1, ev + r["touch_count"])
        for r in pa:
            if agg.get(r["account_id"], (0, 0)) != (r["session_count"], r["event_count"]):
                return False, f"account row inconsistent for {r['account_id']}"
        return True, "cross-artifact totals and file set consistent"

    for cid, fn in [
        ("inputs_preserved", c_inputs),
        ("fact_corrections", c_corr),
        ("session_partition", c_part),
        ("last_touch_attribution", c_channel),
        ("billing_day", c_day),
        ("account_summary", c_acc),
        ("summary_json", c_summary),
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
