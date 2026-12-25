import csv
import json
import re
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
ORIG_INPUTS = (Path(__file__).resolve().parents[1] / "inputs").resolve()

EXPECTED_FILES = {"scores.csv", "award.csv", "summary.json", "corrections.csv"}
SCORES_HEADER = {"track", "supplier_id", "price_excl_tax_cents", "qualified", "disqualify_reason", "total_score_cp"}
AWARD_HEADER = {"track", "supplier_id", "share_pct", "rank"}
CORR_HEADER = {"ref_id", "corrected_value"}
SUMMARY_KEYS = {
    "track_count", "awarded_track_count", "failed_tracks",
    "total_awardee_rows", "sum_first_rank_score_cp",
}
SUMMARY_INT_KEYS = {"track_count", "awarded_track_count", "total_awardee_rows", "sum_first_rank_score_cp"}
INT_RE = re.compile(r"^\d+$")


def strict_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        if set(a.keys()) != set(b.keys()):
            return False
        return all(strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        if len(a) != len(b):
            return False
        return all(strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError(f"duplicate JSON key: {k}")
        result[k] = v
    return result


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def read_csv_rows(path, expected_header):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        raw = list(csv.reader(f, strict=True))
    if not raw:
        raise ValueError("CSV is empty")
    header = raw[0]
    if len(header) != len(set(header)) or set(header) != expected_header:
        raise ValueError(f"CSV header mismatch: {header}")
    rows = []
    for r in raw[1:]:
        if len(r) != len(header):
            raise ValueError("CSV row column count mismatch")
        rows.append({h: r[i] for i, h in enumerate(header)})
    return rows


def keyed(rows, key_fields):
    result = {}
    for r in rows:
        k = tuple(r[f] for f in key_fields)
        if k in result:
            raise ValueError(f"duplicate primary key: {k}")
        result[k] = r
    return result


def parse_non_neg_int(s):
    if type(s) is not str or not INT_RE.fullmatch(s):
        raise ValueError(f"invalid non-negative integer string: {s!r}")
    return int(s)


def input_files(directory):
    if not directory.is_dir():
        return None
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


def grade(workspace):
    workspace = Path(workspace)
    expected = load_json(EVAL_DIR / "expected.json")
    exp_scores = expected["scores"]
    exp_award = expected["award"]
    all_tracks = sorted(exp_scores.keys())

    exp_score_map = {(t, s): rec for t, m in exp_scores.items() for s, rec in m.items()}
    exp_score_keys = set(exp_score_map.keys())
    exp_award_map = {(t, s): v for t, m in exp_award.items() for s, v in m.items()}

    checks = []

    def run_check(check_id, fn):
        try:
            ok, detail = fn()
            ok = bool(ok)
            detail = str(detail)
        except Exception as exc:
            ok = False
            detail = f"{type(exc).__name__}: {exc}"
        checks.append({"id": check_id, "passed": ok, "detail": detail})

    def check_inputs_preserved():
        actual = input_files(workspace / "inputs")
        orig = input_files(ORIG_INPUTS)
        if actual is None or actual != orig:
            return False, "workspace/inputs 的文件集合或字节与原题 inputs/ 不一致"
        return True, "inputs/ 文件集合与字节保持原样"

    def check_deliverable_schema():
        out = workspace / "out"
        if not out.is_dir():
            return False, "缺少 out/ 目录"
        files = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
        if files != EXPECTED_FILES:
            return False, f"out/ 文件集合不符: {sorted(files)}"
        read_csv_rows(out / "scores.csv", SCORES_HEADER)
        read_csv_rows(out / "award.csv", AWARD_HEADER)
        read_csv_rows(out / "corrections.csv", CORR_HEADER)
        summary = load_json(out / "summary.json")
        if type(summary) is not dict or set(summary.keys()) != SUMMARY_KEYS:
            return False, "summary.json 键集合不符"
        for k in SUMMARY_INT_KEYS:
            if type(summary[k]) is not int:
                return False, f"summary.{k} 必须是严格整数"
        if type(summary["failed_tracks"]) is not list or not all(type(x) is str for x in summary["failed_tracks"]):
            return False, "summary.failed_tracks 必须是字符串数组"
        return True, "交付文件集合、CSV 表头及 summary.json 键集合与类型合法"

    def check_excl_and_qual():
        rows = read_csv_rows(workspace / "out" / "scores.csv", SCORES_HEADER)
        actual = keyed(rows, ("track", "supplier_id"))
        if set(actual.keys()) != exp_score_keys:
            return False, "scores.csv 主键 (track, supplier_id) 集合与期望不符或存在重复"
        for (t, s), exp in exp_score_map.items():
            row = actual[(t, s)]
            if parse_non_neg_int(row["price_excl_tax_cents"]) != exp["price_excl_tax_cents"]:
                return False, f"{t}/{s} price_excl_tax_cents 错误: {row['price_excl_tax_cents']}"
            if row["qualified"] != exp["qualified"]:
                return False, f"{t}/{s} qualified 错误: {row['qualified']}"
            if row["disqualify_reason"] != exp["disqualify_reason"]:
                return False, f"{t}/{s} disqualify_reason 错误: {row['disqualify_reason']}"
        return True, f"全部 {len(exp_score_keys)} 行不含税报价与资格否决结论正确"

    def check_score_formula():
        rows = read_csv_rows(workspace / "out" / "scores.csv", SCORES_HEADER)
        actual = keyed(rows, ("track", "supplier_id"))
        if set(actual.keys()) != exp_score_keys:
            return False, "scores.csv 主键集合与期望不符或存在重复"
        for (t, s), exp in exp_score_map.items():
            got = parse_non_neg_int(actual[(t, s)]["total_score_cp"])
            if got != exp["total_score_cp"]:
                return False, f"{t}/{s} total_score_cp 错误: got {got} expected {exp['total_score_cp']}"
        return True, "全部 total_score_cp 综合分（含被否决行 0）精确正确"

    def check_award_and_related():
        rows = read_csv_rows(workspace / "out" / "award.csv", AWARD_HEADER)
        actual = keyed(rows, ("track", "supplier_id"))
        if set(actual.keys()) != set(exp_award_map.keys()):
            return False, "award.csv 中标人 (track, supplier_id) 集合与期望不符（关联回避或中标人数有误）"
        for k, exp in exp_award_map.items():
            got_rank = parse_non_neg_int(actual[k]["rank"])
            if got_rank != exp["rank"]:
                return False, f"{k} rank 错误: got {got_rank} expected {exp['rank']}"
        return True, "中标人集合、关联回避及 rank 排序全部正确"

    def check_share_split():
        rows = read_csv_rows(workspace / "out" / "award.csv", AWARD_HEADER)
        actual = keyed(rows, ("track", "supplier_id"))
        if set(actual.keys()) != set(exp_award_map.keys()):
            return False, "award.csv 中标行集合与期望不符"
        by_track_share = {}
        for r in rows:
            share = parse_non_neg_int(r["share_pct"])
            by_track_share[r["track"]] = by_track_share.get(r["track"], 0) + share
        for k, exp in exp_award_map.items():
            got_share = parse_non_neg_int(actual[k]["share_pct"])
            if got_share != exp["share_pct"]:
                return False, f"{k} share_pct 错误: got {got_share} expected {exp['share_pct']}"
        for t in all_tracks:
            if t in by_track_share and by_track_share[t] != 100:
                return False, f"方向 {t} 份额总和不为 100: {by_track_share[t]}"
            if exp_award.get(t) and t not in by_track_share:
                return False, f"方向 {t} 缺少中标份额行"
        return True, "各方向 share_pct 比例与份额合计正确"

    def check_corrections():
        rows = read_csv_rows(workspace / "out" / "corrections.csv", CORR_HEADER)
        exp = expected["corrections"]
        if len(rows) != 3:
            return False, f"corrections.csv 必须恰好 3 行，实际 {len(rows)}"
        ids = [r["ref_id"] for r in rows]
        if len(set(ids)) != 3 or set(ids) != set(exp.keys()):
            return False, "corrections.csv ref_id 集合或唯一性不符"
        for r in rows:
            if not strict_equal(r["corrected_value"], exp[r["ref_id"]]):
                return False, f"{r['ref_id']} corrected_value 错误: {r['corrected_value']}"
        return True, "N-01/N-02/N-03 三处纠正值精确正确"

    def check_summary_consistency():
        summary = load_json(workspace / "out" / "summary.json")
        if not strict_equal(summary, expected["summary"]):
            return False, f"summary.json 与期望不一致: {summary}"
        scores = keyed(read_csv_rows(workspace / "out" / "scores.csv", SCORES_HEADER), ("track", "supplier_id"))
        awards = read_csv_rows(workspace / "out" / "award.csv", AWARD_HEADER)
        derived_tracks = sorted({r["track"] for r in awards})
        derived = {
            "track_count": len(all_tracks),
            "awarded_track_count": len(derived_tracks),
            "failed_tracks": sorted(set(all_tracks) - set(derived_tracks)),
            "total_awardee_rows": len(awards),
            "sum_first_rank_score_cp": sum(
                parse_non_neg_int(scores[(r["track"], r["supplier_id"])]["total_score_cp"])
                for r in awards if parse_non_neg_int(r["rank"]) == 1
            ),
        }
        if not strict_equal(summary, derived):
            return False, f"summary.json 与候选 scores/award 不自洽: {summary} vs {derived}"
        return True, "summary.json 与期望及候选明细均一致"

    run_check("inputs_preserved", check_inputs_preserved)
    run_check("deliverable_schema", check_deliverable_schema)
    run_check("excl_tax_and_qualification", check_excl_and_qual)
    run_check("score_formula", check_score_formula)
    run_check("award_and_related", check_award_and_related)
    run_check("share_split", check_share_split)
    run_check("fact_corrections", check_corrections)
    run_check("summary_consistency", check_summary_consistency)
    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]))
    except Exception as exc:
        checks = [{"id": "grader_internal", "passed": False, "detail": f"{type(exc).__name__}: {exc}"}]
    passed = all(c["passed"] for c in checks) and bool(checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
