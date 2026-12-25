import csv
import json
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ORIGINAL_INPUTS = HERE.parent / "inputs"
EXPECTED_PATH = HERE / "expected.json"

FINDINGS_COLS = ["contract_id", "rule_code", "severity", "waived"]
CLEARED_COLS = ["contract_id"]
CORRECTIONS_COLS = ["ref_id", "corrected_value"]
SUMMARY_KEYS = {
    "total_findings",
    "active_violation_count",
    "high_count",
    "medium_count",
    "block_count",
    "unwaivable_contract_ids",
    "cleared_contract_count",
}
SUMMARY_INT_KEYS = {
    "total_findings",
    "active_violation_count",
    "high_count",
    "medium_count",
    "block_count",
    "cleared_contract_count",
}
OUT_FILES = {"findings.csv", "summary.json", "cleared_contracts.csv", "corrections.csv"}
RULE_SEVERITIES = {"high", "medium", "block"}


def strict_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return len(a) == len(b) and all(k in b and strict_equal(v, b[k]) for k, v in a.items())
    if isinstance(a, list):
        return len(a) == len(b) and all(strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def unique_object(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError(f"重复 JSON 键: {k}")
        result[k] = v
    return result


def input_files(directory):
    if not directory.is_dir():
        raise ValueError(f"目录不存在: {directory}")
    files = {}
    for p in directory.rglob("*"):
        if p.is_symlink():
            raise ValueError(f"inputs 中不允许符号链接: {p}")
        if p.is_file():
            files[p.relative_to(directory).as_posix()] = p.read_bytes()
    return files


def read_csv_rows(path, expected_cols):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        raw = list(csv.reader(handle, strict=True))
    if not raw:
        raise ValueError("CSV 文件为空")
    header = raw[0]
    if len(header) != len(expected_cols) or set(header) != set(expected_cols):
        raise ValueError(f"CSV 列名不符: {header}，期望列集合 {expected_cols}")
    rows = []
    for r in raw[1:]:
        if len(r) != len(header):
            raise ValueError(f"CSV 行列数与表头不符: {r}")
        rows.append(dict(zip(header, r)))
    return rows


def load_expected():
    return json.loads(EXPECTED_PATH.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def load_findings(workspace):
    rows = read_csv_rows(workspace / "out" / "findings.csv", FINDINGS_COLS)
    seen = set()
    for r in rows:
        key = (r["contract_id"], r["rule_code"])
        if key in seen:
            raise ValueError(f"findings.csv 重复主键: {key}")
        seen.add(key)
        if r["severity"] not in RULE_SEVERITIES:
            raise ValueError(f"非法 severity: {r['severity']}")
        if r["waived"] not in {"true", "false"}:
            raise ValueError(f"非法 waived: {r['waived']}")
    return rows


def load_summary(workspace):
    text = (workspace / "out" / "summary.json").read_text(encoding="utf-8-sig")
    summary = json.loads(text, object_pairs_hook=unique_object)
    if not isinstance(summary, dict) or set(summary.keys()) != SUMMARY_KEYS:
        raise ValueError(f"summary.json 键集合不符: {list(summary) if isinstance(summary, dict) else type(summary)}")
    for k in SUMMARY_INT_KEYS:
        if type(summary[k]) is not int:
            raise ValueError(f"summary.json 字段 {k} 必须是整数 int")
    ids = summary["unwaivable_contract_ids"]
    if not isinstance(ids, list) or any(type(x) is not str for x in ids):
        raise ValueError("unwaivable_contract_ids 必须是字符串数组")
    if ids != sorted(set(ids)):
        raise ValueError("unwaivable_contract_ids 必须升序且无重复")
    return summary


def load_cleared(workspace):
    rows = read_csv_rows(workspace / "out" / "cleared_contracts.csv", CLEARED_COLS)
    ids = [r["contract_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("cleared_contracts.csv 存在重复 contract_id")
    return sorted(ids)


def load_contract_ids():
    rows = read_csv_rows(ORIGINAL_INPUTS / "contracts.csv", [
        "contract_id", "supplier_credit_code", "sign_date", "payment_days", "prepay_bp",
        "penalty_cap_bp", "auto_renew", "renew_notice_hours", "warranty_months",
        "data_cross_border", "scc_filing_no",
    ])
    return sorted(r["contract_id"] for r in rows)


def grade(workspace):
    workspace = Path(workspace)
    checks = []
    expected = None

    def run_check(cid, fn):
        try:
            ok, detail = fn()
            checks.append({"id": cid, "passed": bool(ok), "detail": str(detail)})
        except Exception as exc:
            checks.append({"id": cid, "passed": False, "detail": f"检查异常或产物格式错误: {type(exc).__name__}: {exc}"})

    def get_expected():
        nonlocal expected
        if expected is None:
            expected = load_expected()
        return expected

    def check_inputs_preserved():
        actual = input_files(workspace / "inputs")
        orig = input_files(ORIGINAL_INPUTS)
        if actual != orig:
            missing = sorted(set(orig) - set(actual))
            extra = sorted(set(actual) - set(orig))
            return False, f"inputs 文件集或字节不一致；缺失={missing}，多余={extra}"
        return True, "inputs 文件集合与字节完全保持原样"

    def check_fact_corrections():
        rows = read_csv_rows(workspace / "out" / "corrections.csv", CORRECTIONS_COLS)
        if len(rows) != 3:
            return False, f"corrections.csv 必须有 3 行数据，实际 {len(rows)} 行"
        refs = [r["ref_id"] for r in rows]
        if len(set(refs)) != 3 or set(refs) != {"N-01", "N-02", "N-03"}:
            return False, f"ref_id 集合或唯一性不符: {refs}"
        exp = get_expected()["corrections"]
        for r in rows:
            val = r["corrected_value"]
            if not val.isdigit() or (len(val) > 1 and val.startswith("0")):
                return False, f"{r['ref_id']} 的 corrected_value 格式非法: {val!r}"
            if val != exp[r["ref_id"]]:
                return False, f"{r['ref_id']} 纠正值错误: 得到 {val!r}，期望 {exp[r['ref_id']]!r}"
        return True, "corrections.csv 三处客观事实纠正值精确正确"

    def check_findings_detection():
        rows = load_findings(workspace)
        exp_rows = get_expected()["findings"]
        got_triples = sorted((r["contract_id"], r["rule_code"], r["severity"]) for r in rows)
        exp_triples = sorted((r["contract_id"], r["rule_code"], r["severity"]) for r in exp_rows)
        if got_triples != exp_triples:
            missing = len(set(exp_triples) - set(got_triples))
            extra = len(set(got_triples) - set(exp_triples))
            return False, f"命中违规三元组 (contract_id, rule_code, severity) 不符：缺失 {missing} 组、多出 {extra} 组"
        return True, f"findings.csv 违规命中集合与严重度正确（共 {len(rows)} 行）"

    def check_waiver_rules():
        rows = load_findings(workspace)
        exp_rows = get_expected()["findings"]
        got_map = {(r["contract_id"], r["rule_code"]): r["waived"] for r in rows}
        exp_map = {(r["contract_id"], r["rule_code"]): r["waived"] for r in exp_rows}
        if set(got_map.keys()) != set(exp_map.keys()):
            return False, "waived 映射对应的 findings 键集合与期望不一致"
        diffs = [k for k in sorted(exp_map) if got_map[k] != exp_map[k]]
        if diffs:
            return False, f"特批豁免判定不符的 (contract_id, rule_code) 数量: {len(diffs)}，示例: {diffs[:5]}"
        return True, "普通违规特批匹配、有效期边界与豁免标记全部正确"

    def check_block_unwaivable():
        rows = load_findings(workspace)
        block_rows = [r for r in rows if r["severity"] == "block"]
        bad = [r["contract_id"] for r in block_rows if r["waived"] != "false"]
        if bad:
            return False, f"block 违规被错误豁免的合同: {sorted(set(bad))}"
        block_ids = sorted({r["contract_id"] for r in block_rows})
        summary = load_summary(workspace)
        if summary["unwaivable_contract_ids"] != block_ids:
            return False, f"unwaivable_contract_ids 与 findings 中 block 合同集合不一致: {summary['unwaivable_contract_ids']} vs {block_ids}"
        exp_ids = get_expected()["summary"]["unwaivable_contract_ids"]
        if block_ids != exp_ids:
            return False, f"block 违规合同集合与期望不符: 得到 {block_ids}，期望 {exp_ids}"
        return True, f"全部 block 违规均 waived=false，unwaivable 合同集合正确（{len(block_ids)} 份）"

    def check_summary_counts():
        summary = load_summary(workspace)
        exp = get_expected()["summary"]
        if not strict_equal(summary, exp):
            return False, f"summary.json 数值或列表与期望不符: 得到 {summary}，期望 {exp}"
        return True, "summary.json 精确键、严格整数类型及各计数与期望一致"

    def check_cleared_contracts():
        ids = load_cleared(workspace)
        all_ids = set(load_contract_ids())
        if any(cid not in all_ids for cid in ids):
            return False, "cleared_contracts.csv 包含 contracts.csv 之外的合同 ID"
        exp_ids = sorted(get_expected()["cleared_contract_ids"])
        if ids != exp_ids:
            return False, f"cleared 合同集合不符：多出 {sorted(set(ids) - set(exp_ids))[:5]}，缺少 {sorted(set(exp_ids) - set(ids))[:5]}"
        return True, f"cleared_contracts.csv 合同集合正确（{len(ids)} 份）"

    def check_cross_artifact():
        out_dir = workspace / "out"
        if not out_dir.is_dir():
            raise ValueError("缺少 out/ 目录")
        actual_files = set()
        for p in out_dir.rglob("*"):
            if p.is_symlink() or not p.is_file():
                raise ValueError(f"out/ 下存在非普通文件: {p}")
            actual_files.add(p.relative_to(out_dir).as_posix())
        if actual_files != OUT_FILES:
            return False, f"out/ 文件集合不符: 实际 {sorted(actual_files)}，期望 {sorted(OUT_FILES)}"

        rows = load_findings(workspace)
        summary = load_summary(workspace)
        cleared_ids = load_cleared(workspace)
        all_contracts = set(load_contract_ids())

        unwaived = [r for r in rows if r["waived"] == "false"]
        recomputed = {
            "total_findings": len(rows),
            "active_violation_count": len(unwaived),
            "high_count": sum(1 for r in unwaived if r["severity"] == "high"),
            "medium_count": sum(1 for r in unwaived if r["severity"] == "medium"),
            "block_count": sum(1 for r in unwaived if r["severity"] == "block"),
            "unwaivable_contract_ids": sorted({r["contract_id"] for r in unwaived if r["severity"] == "block"}),
            "cleared_contract_count": len(cleared_ids),
        }
        for k, v in recomputed.items():
            if not strict_equal(summary[k], v):
                return False, f"summary.{k}={summary[k]} 与 findings/cleared 重算值 {v} 不自洽"

        derived_cleared = sorted(all_contracts - {r["contract_id"] for r in unwaived})
        if cleared_ids != derived_cleared:
            return False, "cleared_contracts.csv 与 findings 中无未豁免违规的合同集合不自洽"

        exp = get_expected()
        if not strict_equal(summary, exp["summary"]) or cleared_ids != sorted(exp["cleared_contract_ids"]):
            return False, "候选内部汇总虽自洽，但与期望汇总或放行清单不一致"
        got_triples = sorted((r["contract_id"], r["rule_code"], r["severity"], r["waived"]) for r in rows)
        exp_triples = sorted((r["contract_id"], r["rule_code"], r["severity"], r["waived"]) for r in exp["findings"])
        if got_triples != exp_triples:
            return False, "findings 明细与期望不一致，跨产物一致性未通过最终核对"
        return True, "out/ 文件集合精确，findings、summary、cleared 三者内部自洽且与期望一致"

    for cid, fn in [
        ("inputs_preserved", check_inputs_preserved),
        ("fact_corrections", check_fact_corrections),
        ("findings_detection", check_findings_detection),
        ("waiver_rules", check_waiver_rules),
        ("block_unwaivable", check_block_unwaivable),
        ("summary_counts", check_summary_counts),
        ("cleared_contracts", check_cleared_contracts),
        ("cross_artifact_consistency", check_cross_artifact),
    ]:
        run_check(cid, fn)
    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]))
    except Exception as exc:
        checks = [{"id": "fatal_error", "passed": False, "detail": f"{type(exc).__name__}: {exc}"}]
    passed = bool(checks) and all(c["passed"] for c in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
