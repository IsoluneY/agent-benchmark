import csv
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, getcontext
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
TASK_ROOT = EVAL_DIR.parent
ORIG_INPUTS = TASK_ROOT / "inputs"
CHECK_IDS = [
    "inputs_preserved", "deliverable_schema", "excl_tax_and_qualification", "score_formula",
    "award_feasibility", "global_optimum", "fact_corrections", "summary_consistency",
]
EXPECTED_FILES = {"scores.csv", "award.csv", "summary.json", "corrections.csv"}
SCORES_HEADER = {"track", "supplier_id", "price_excl_tax_cents", "qualified", "disqualify_reason", "total_score_cp"}
AWARD_HEADER = {"track", "supplier_id", "share_pct", "rank"}
SUMMARY_KEYS = {"track_count", "awarded_track_count", "failed_tracks", "total_awardee_rows", "objective_value_cp", "per_track_value_cp"}
INT_KEYS = {"track_count", "awarded_track_count", "total_awardee_rows", "objective_value_cp"}
INT_RE = re.compile(r"^\d+$")
BID_DATE = "2026-11-20"
getcontext().prec = 50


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


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def read_csv_rows(path, columns):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        raw = list(csv.reader(f, strict=True))
    if not raw:
        raise ValueError("empty CSV")
    header = raw[0]
    if len(header) != len(set(header)) or set(header) != set(columns):
        raise ValueError(f"header mismatch: {header}")
    rows = []
    for values in raw[1:]:
        if len(values) != len(header):
            raise ValueError("row width mismatch")
        rows.append(dict(zip(header, values)))
    return rows


def keyed(rows, fields):
    result = {}
    for r in rows:
        key = tuple(r[f] for f in fields)
        if key in result:
            raise ValueError(f"duplicate key {key}")
        result[key] = r
    return result


def to_int(value):
    if type(value) is not str or not INT_RE.fullmatch(value):
        raise ValueError(f"invalid non-negative integer string: {value!r}")
    return int(value)


def file_map(directory):
    if not directory.is_dir():
        return None
    return {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def round_int(x):
    return int(x.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def recompute_scores():
    with (ORIG_INPUTS / "suppliers.csv").open(encoding="utf-8-sig", newline="") as f:
        suppliers = {r["supplier_id"]: r for r in csv.DictReader(f)}
    with (ORIG_INPUTS / "limits.csv").open(encoding="utf-8-sig", newline="") as f:
        limits = {r["track"]: int(r["max_price_excl_tax_cents"]) for r in csv.DictReader(f)}
    with (ORIG_INPUTS / "bids.csv").open(encoding="utf-8-sig", newline="") as f:
        bids = list(csv.DictReader(f))
    rows = []
    for b in bids:
        sup = suppliers[b["supplier_id"]]
        excl = round_int(Decimal(int(b["price_incl_tax_cents"])) * 10000 / Decimal(10000 + int(b["tax_pct"]) * 100))
        reason = ""
        if sup["blacklisted"] == "true":
            reason = "blacklisted"
        elif sup["cert_expiry_date"] < BID_DATE:
            reason = "cert_expired"
        elif excl > limits[b["track"]]:
            reason = "over_limit"
        elif int(sup["perf_cp"]) < 6000:
            reason = "low_perf"
        rows.append({
            "track": b["track"], "supplier_id": b["supplier_id"], "price_excl_tax_cents": excl,
            "qualified": "true" if not reason else "false", "disqualify_reason": reason,
            "total_score_cp": 0, "related_group_id": sup["related_group_id"],
        })
    for track in sorted(limits):
        qualified = [r for r in rows if r["track"] == track and r["qualified"] == "true"]
        if not qualified:
            continue
        minimum = min(r["price_excl_tax_cents"] for r in qualified)
        for r in qualified:
            sup = suppliers[r["supplier_id"]]
            value = Decimal(minimum) * 5000 / Decimal(r["price_excl_tax_cents"])
            value += (Decimal(int(sup["perf_cp"])) * 35 + Decimal(int(sup["tech_cp"])) * 15) / 100
            r["total_score_cp"] = round_int(value)
    return rows, suppliers, sorted(limits)


def ranked_by_track(score_rows, tracks):
    return {
        t: sorted((r for r in score_rows if r["track"] == t and r["qualified"] == "true"),
                  key=lambda r: (-r["total_score_cp"], r["supplier_id"]))
        for t in tracks
    }


def make_options(ranked):
    options = []
    for r in ranked:
        options.append((r["total_score_cp"] * 100, ((r["supplier_id"], 100, 1),)))
    for i, first in enumerate(ranked):
        for second in ranked[i + 1:]:
            if first["related_group_id"] == second["related_group_id"]:
                continue
            if first["total_score_cp"] - second["total_score_cp"] < 800:
                options.append((first["total_score_cp"] * 70 + second["total_score_cp"] * 30,
                                ((first["supplier_id"], 70, 1), (second["supplier_id"], 30, 2))))
    return options


def independent_optimum(score_rows, suppliers, tracks):
    supplier_ids = sorted(suppliers)
    idx = {sid: i for i, sid in enumerate(supplier_ids)}
    ranked = ranked_by_track(score_rows, tracks)
    states = {(0,) * len(supplier_ids): 0}
    for track in tracks:
        options = make_options(ranked[track])
        next_states = {}
        for usage, base in states.items():
            feasible = []
            for value, rows in options:
                if all(usage[idx[sid]] < 2 for sid, _, _ in rows):
                    feasible.append((value, rows))
            if not feasible:
                next_states[usage] = max(next_states.get(usage, -1), base)
                continue
            for value, rows in feasible:
                new_usage = list(usage)
                for sid, _, _ in rows:
                    new_usage[idx[sid]] += 1
                new_usage = tuple(new_usage)
                next_states[new_usage] = max(next_states.get(new_usage, -1), base + value)
        states = next_states
    return max(states.values())


def load_awards(workspace):
    rows = read_csv_rows(workspace / "out" / "award.csv", AWARD_HEADER)
    keyed(rows, ("track", "supplier_id"))
    typed = []
    for r in rows:
        typed.append({"track": r["track"], "supplier_id": r["supplier_id"],
                      "share_pct": to_int(r["share_pct"]), "rank": to_int(r["rank"])})
    return typed


def award_values(awards, score_map, tracks):
    per_track = {t: 0 for t in tracks}
    for r in awards:
        key = (r["track"], r["supplier_id"])
        if key not in score_map:
            raise ValueError(f"unknown award row {key}")
        per_track[r["track"]] += score_map[key]["total_score_cp"] * r["share_pct"]
    return per_track


def grade(workspace):
    workspace = Path(workspace)
    expected = load_json(EVAL_DIR / "expected.json")
    checks = []

    def run(cid, fn):
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        checks.append({"id": cid, "passed": bool(ok), "detail": str(detail)})

    def c_inputs():
        same = file_map(workspace / "inputs") == file_map(ORIG_INPUTS)
        return same, "inputs preserved" if same else "inputs missing or modified"

    def c_schema():
        out = workspace / "out"
        files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()} if out.is_dir() else set()
        if files != EXPECTED_FILES:
            return False, f"out file set mismatch: {sorted(files)}"
        read_csv_rows(out / "scores.csv", SCORES_HEADER)
        read_csv_rows(out / "award.csv", AWARD_HEADER)
        read_csv_rows(out / "corrections.csv", ["ref_id", "corrected_value"])
        summary = load_json(out / "summary.json")
        if type(summary) is not dict or set(summary) != SUMMARY_KEYS:
            return False, "summary key set mismatch"
        if any(type(summary[k]) is not int or summary[k] < 0 for k in INT_KEYS):
            return False, "summary integer type/range mismatch"
        if type(summary["failed_tracks"]) is not list or not all(type(x) is str for x in summary["failed_tracks"]):
            return False, "failed_tracks must be a string list"
        per = summary["per_track_value_cp"]
        if type(per) is not dict or not all(type(k) is str and type(v) is int and v >= 0 for k, v in per.items()):
            return False, "per_track_value_cp must map strings to non-negative integers"
        return True, "deliverable schemas valid"

    def c_excl():
        expected_rows, _, _ = recompute_scores()
        exp = {(r["track"], r["supplier_id"]): r for r in expected_rows}
        got = keyed(read_csv_rows(workspace / "out" / "scores.csv", SCORES_HEADER), ("track", "supplier_id"))
        if set(got) != set(exp):
            return False, "scores primary key set mismatch"
        for key, e in exp.items():
            r = got[key]
            if to_int(r["price_excl_tax_cents"]) != e["price_excl_tax_cents"] or r["qualified"] != e["qualified"] or r["disqualify_reason"] != e["disqualify_reason"]:
                return False, f"price/qualification mismatch at {key}"
        return True, f"all {len(exp)} prices and qualification decisions correct"

    def c_scores():
        expected_rows, _, _ = recompute_scores()
        exp = {(r["track"], r["supplier_id"]): r["total_score_cp"] for r in expected_rows}
        got = keyed(read_csv_rows(workspace / "out" / "scores.csv", SCORES_HEADER), ("track", "supplier_id"))
        if set(got) != set(exp):
            return False, "scores primary key set mismatch"
        for key, value in exp.items():
            if to_int(got[key]["total_score_cp"]) != value:
                return False, f"total_score_cp mismatch at {key}"
        return True, "all integer centi-point scores correct"

    def c_award_feasible():
        score_rows, suppliers, tracks = recompute_scores()
        score_map = {(r["track"], r["supplier_id"]): r for r in score_rows}
        ranked = ranked_by_track(score_rows, tracks)
        awards = load_awards(workspace)
        if any(r["track"] not in tracks or r["share_pct"] <= 0 for r in awards):
            return False, "unknown track or non-positive award share"
        by_track = {t: [] for t in tracks}
        for r in awards:
            by_track[r["track"]].append(r)
        counts = {sid: 0 for sid in suppliers}
        for r in awards:
            counts[r["supplier_id"]] += 1
        if any(v > 2 for v in counts.values()):
            return False, "supplier positive-share track capacity exceeded"
        for track in tracks:
            actual = tuple(sorted(((r["supplier_id"], r["share_pct"], r["rank"]) for r in by_track[track]), key=lambda x: x[2]))
            valid_options = {rows for _, rows in make_options(ranked[track])}
            if actual:
                if actual not in valid_options:
                    return False, f"track {track} is not a rank/related-group/share-valid option"
            elif ranked[track] and any(counts[r["supplier_id"]] < 2 for r in ranked[track]):
                return False, f"track {track} was voluntarily failed despite remaining capacity"
        return True, "award options, related groups, shares and global capacities valid"

    def c_global():
        score_rows, suppliers, tracks = recompute_scores()
        score_map = {(r["track"], r["supplier_id"]): r for r in score_rows}
        awards = load_awards(workspace)
        per = award_values(awards, score_map, tracks)
        value = sum(per.values())
        optimum = independent_optimum(score_rows, suppliers, tracks)
        summary = load_json(workspace / "out" / "summary.json")
        ok = value == optimum and type(summary.get("objective_value_cp")) is int and summary["objective_value_cp"] == value
        return ok, f"candidate and summary equal independent optimum {optimum}" if ok else f"candidate/summary value {value}/{summary.get('objective_value_cp')} != optimum {optimum}"

    def c_corr():
        rows = read_csv_rows(workspace / "out" / "corrections.csv", ["ref_id", "corrected_value"])
        if len(rows) != 3 or len({r["ref_id"] for r in rows}) != 3:
            return False, "corrections must contain three unique ref_ids"
        got = {r["ref_id"]: r["corrected_value"] for r in rows}
        ok = strict_equal(got, expected["corrections"])
        return ok, "corrections match" if ok else f"corrections mismatch: {got}"

    def c_summary():
        _, _, tracks = recompute_scores()
        score_rows, _, _ = recompute_scores()
        score_map = {(r["track"], r["supplier_id"]): r for r in score_rows}
        awards = load_awards(workspace)
        per = award_values(awards, score_map, tracks)
        awarded = {r["track"] for r in awards}
        derived = {
            "track_count": len(tracks), "awarded_track_count": len(awarded),
            "failed_tracks": sorted(set(tracks) - awarded), "total_awardee_rows": len(awards),
            "objective_value_cp": sum(per.values()), "per_track_value_cp": per,
        }
        summary = load_json(workspace / "out" / "summary.json")
        ok = strict_equal(summary, derived)
        return ok, "summary agrees with candidate award details" if ok else f"summary mismatch: {summary} vs {derived}"

    for cid, fn in [
        ("inputs_preserved", c_inputs), ("deliverable_schema", c_schema),
        ("excl_tax_and_qualification", c_excl), ("score_formula", c_scores),
        ("award_feasibility", c_award_feasible), ("global_optimum", c_global),
        ("fact_corrections", c_corr), ("summary_consistency", c_summary),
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
