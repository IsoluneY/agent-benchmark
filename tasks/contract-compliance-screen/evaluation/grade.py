import csv
import json
import re
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ORIGINAL_INPUTS = (Path(__file__).resolve().parents[1] / "inputs").resolve()
EXPECTED_PATH = HERE / "expected.json"
AUDIT_CUTOFF = "2026-12-15"
VERSION_COLS = [
    "contract_id", "payment_days", "prepay_bp", "penalty_cap_bp", "auto_renew",
    "renew_notice_hours", "warranty_months", "data_cross_border", "scc_filing_no",
]
INT_FIELDS = {"payment_days", "prepay_bp", "penalty_cap_bp", "renew_notice_hours", "warranty_months"}
BOOL_FIELDS = {"auto_renew", "data_cross_border"}
FINDINGS_COLS = ["contract_id", "rule_code", "severity", "waived"]
REVOKED_COLS = ["contract_id", "exemption_id", "revoked_effective_date"]
CLEARED_COLS = ["contract_id"]
CORRECTIONS_COLS = ["ref_id", "corrected_value"]
SUMMARY_KEYS = {
    "total_findings", "active_violation_count", "high_count", "medium_count", "block_count",
    "unwaivable_contract_ids", "cleared_contract_count", "amended_contract_count",
    "revoked_exemption_count",
}
SUMMARY_INT_KEYS = SUMMARY_KEYS - {"unwaivable_contract_ids"}
OUT_FILES = {
    "contract_versions.csv", "findings.csv", "revoked_exemptions.csv", "summary.json",
    "cleared_contracts.csv", "corrections.csv",
}
INT_RE = re.compile(r"^[+-]?\d+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def strict_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return set(a) == set(b) and all(strict_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(strict_equal(x, y) for x, y in zip(a, b))
    return a == b


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复 JSON 键: {key}")
        result[key] = value
    return result


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def input_files(directory):
    if not directory.is_dir():
        raise ValueError("inputs 目录不存在")
    files = {}
    for path in directory.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"inputs 不允许符号链接: {path}")
        if path.is_file():
            files[path.relative_to(directory).as_posix()] = path.read_bytes()
    return files


def read_csv_rows(path, expected_cols):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        raw = list(csv.reader(handle, strict=True))
    if not raw:
        raise ValueError("CSV 文件为空")
    header = raw[0]
    if len(header) != len(set(header)) or len(header) != len(expected_cols) or set(header) != set(expected_cols):
        raise ValueError(f"CSV 列名不符: {header}")
    rows = []
    for row in raw[1:]:
        if len(row) != len(header):
            raise ValueError("CSV 行列数不符")
        rows.append(dict(zip(header, row)))
    return rows


def norm_code(value):
    return value.strip().upper()


def independent_truth():
    """Independent cutoff replay and waiver computation; does not import reference."""
    contracts = read_csv_rows(ORIGINAL_INPUTS / "contracts.csv", [
        "contract_id", "supplier_credit_code", "sign_date", "payment_days", "prepay_bp",
        "penalty_cap_bp", "auto_renew", "renew_notice_hours", "warranty_months",
        "data_cross_border", "scc_filing_no",
    ])
    amendments = read_csv_rows(ORIGINAL_INPUTS / "amendments.csv", [
        "amendment_id", "contract_id", "sign_date", "effective_date", "field", "new_value",
    ])
    exemptions = read_csv_rows(ORIGINAL_INPUTS / "exemptions.csv", [
        "exemption_id", "credit_code", "rule_code", "valid_from_date", "valid_until_date",
    ])
    eligible = sorted(
        (a for a in amendments if a["effective_date"] <= AUDIT_CUTOFF),
        key=lambda a: (a["effective_date"], a["sign_date"], a["amendment_id"]),
    )
    by_contract = {}
    for amendment in eligible:
        by_contract.setdefault(amendment["contract_id"], []).append(amendment)

    versions = {}
    revoked_sets = {}
    revoked_rows = []
    amended_ids = set()
    for contract in contracts:
        cid = contract["contract_id"]
        version = {}
        for field in VERSION_COLS[1:]:
            raw = contract[field].strip()
            version[field] = int(raw) if field in INT_FIELDS else raw
        revoked = set()
        for amendment in by_contract.get(cid, []):
            field = amendment["field"]
            value = amendment["new_value"].strip()
            if field == "exemption_revoke":
                revoked.add(value)
                revoked_rows.append({
                    "contract_id": cid,
                    "exemption_id": value,
                    "revoked_effective_date": amendment["effective_date"],
                })
                continue
            if field not in VERSION_COLS[1:]:
                raise ValueError(f"未知协议字段: {field}")
            version[field] = int(value) if field in INT_FIELDS else value
            amended_ids.add(cid)
        versions[cid] = version
        revoked_sets[cid] = revoked

    findings = []
    for contract in contracts:
        cid = contract["contract_id"]
        version = versions[cid]
        hits = []
        if version["payment_days"] < 30:
            hits.append(("payment_days", "high"))
        if version["prepay_bp"] > 3000:
            hits.append(("prepay_ratio", "high"))
        if version["penalty_cap_bp"] < 1000:
            hits.append(("penalty_cap", "high"))
        if version["auto_renew"] == "true" and version["renew_notice_hours"] < 1440:
            hits.append(("auto_renew", "medium"))
        if version["warranty_months"] < 12:
            hits.append(("warranty", "medium"))
        if version["data_cross_border"] == "true" and not version["scc_filing_no"].strip():
            hits.append(("data_export", "block"))
        for rule_code, severity in hits:
            waived = False
            if severity != "block":
                for exemption in exemptions:
                    if exemption["exemption_id"] in revoked_sets[cid]:
                        continue
                    if norm_code(exemption["credit_code"]) != norm_code(contract["supplier_credit_code"]):
                        continue
                    if exemption["rule_code"] != rule_code:
                        continue
                    if (
                        exemption["valid_from_date"] <= AUDIT_CUTOFF <= exemption["valid_until_date"]
                        and contract["sign_date"] <= exemption["valid_until_date"]
                    ):
                        waived = True
                        break
            findings.append({
                "contract_id": cid, "rule_code": rule_code, "severity": severity,
                "waived": "true" if waived else "false",
            })
    findings.sort(key=lambda row: (row["contract_id"], row["rule_code"]))
    revoked_rows.sort(key=lambda row: (row["contract_id"], row["exemption_id"]))
    active = [row for row in findings if row["waived"] == "false"]
    cleared = sorted({row["contract_id"] for row in contracts} - {row["contract_id"] for row in active})
    version_rows = [
        {"contract_id": cid, **versions[cid]} for cid in sorted(versions)
    ]
    summary = {
        "total_findings": len(findings),
        "active_violation_count": len(active),
        "high_count": sum(row["severity"] == "high" for row in active),
        "medium_count": sum(row["severity"] == "medium" for row in active),
        "block_count": sum(row["severity"] == "block" for row in active),
        "unwaivable_contract_ids": sorted({row["contract_id"] for row in active if row["severity"] == "block"}),
        "cleared_contract_count": len(cleared),
        "amended_contract_count": len(amended_ids),
        "revoked_exemption_count": len(revoked_rows),
    }
    return {
        "contract_versions": version_rows,
        "findings": findings,
        "revoked_exemptions": revoked_rows,
        "summary": summary,
        "cleared_contract_ids": cleared,
    }


def load_versions(workspace):
    rows = read_csv_rows(workspace / "out" / "contract_versions.csv", VERSION_COLS)
    result = {}
    for row in rows:
        cid = row["contract_id"]
        if cid in result:
            raise ValueError(f"contract_versions 重复 contract_id: {cid}")
        parsed = {"contract_id": cid}
        for field in INT_FIELDS:
            if not INT_RE.fullmatch(row[field]):
                raise ValueError(f"{cid}.{field} 非十进制整数: {row[field]!r}")
            parsed[field] = int(row[field])
        for field in BOOL_FIELDS:
            if row[field] not in {"true", "false"}:
                raise ValueError(f"{cid}.{field} 非 true/false")
            parsed[field] = row[field]
        parsed["scc_filing_no"] = row["scc_filing_no"]
        result[cid] = parsed
    expected_ids = {row["contract_id"] for row in read_csv_rows(ORIGINAL_INPUTS / "contracts.csv", [
        "contract_id", "supplier_credit_code", "sign_date", "payment_days", "prepay_bp",
        "penalty_cap_bp", "auto_renew", "renew_notice_hours", "warranty_months",
        "data_cross_border", "scc_filing_no",
    ])}
    if set(result) != expected_ids:
        raise ValueError("contract_versions 合同 ID 集合与主表不一致")
    return [result[cid] for cid in sorted(result)]


def load_findings(workspace):
    rows = read_csv_rows(workspace / "out" / "findings.csv", FINDINGS_COLS)
    seen = set()
    for row in rows:
        key = (row["contract_id"], row["rule_code"])
        if key in seen:
            raise ValueError(f"findings 重复主键: {key}")
        seen.add(key)
        if row["severity"] not in {"high", "medium", "block"}:
            raise ValueError("findings severity 非法")
        if row["waived"] not in {"true", "false"}:
            raise ValueError("findings waived 非法")
    return rows


def load_revoked(workspace):
    rows = read_csv_rows(workspace / "out" / "revoked_exemptions.csv", REVOKED_COLS)
    seen = set()
    for row in rows:
        key = (row["contract_id"], row["exemption_id"])
        if key in seen:
            raise ValueError(f"revoked_exemptions 重复主键: {key}")
        seen.add(key)
        if not DATE_RE.fullmatch(row["revoked_effective_date"]):
            raise ValueError("撤销日期格式非法")
    return sorted(rows, key=lambda row: (row["contract_id"], row["exemption_id"]))


def load_summary(workspace):
    summary = load_json(workspace / "out" / "summary.json")
    if type(summary) is not dict or set(summary) != SUMMARY_KEYS:
        raise ValueError("summary.json 精确键集合不符")
    for key in SUMMARY_INT_KEYS:
        if type(summary[key]) is not int:
            raise ValueError(f"summary.{key} 必须为严格 int")
    ids = summary["unwaivable_contract_ids"]
    if type(ids) is not list or any(type(value) is not str for value in ids):
        raise ValueError("unwaivable_contract_ids 必须为字符串数组")
    if ids != sorted(set(ids)):
        raise ValueError("unwaivable_contract_ids 必须升序去重")
    return summary


def load_cleared(workspace):
    rows = read_csv_rows(workspace / "out" / "cleared_contracts.csv", CLEARED_COLS)
    ids = [row["contract_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("cleared_contracts 存在重复 ID")
    return sorted(ids)


def grade(workspace):
    workspace = Path(workspace)
    checks = []
    cached_truth = None
    expected_file = None

    def get_truth():
        nonlocal cached_truth, expected_file
        if cached_truth is None:
            cached_truth = independent_truth()
            expected_file = load_json(EXPECTED_PATH)
            for key, value in cached_truth.items():
                if not strict_equal(expected_file[key], value):
                    raise ValueError(f"expected.json 与独立重放不一致: {key}")
        return cached_truth

    def run_check(check_id, fn):
        try:
            ok, detail = fn()
            checks.append({"id": check_id, "passed": bool(ok), "detail": str(detail)})
        except Exception as exc:
            checks.append({
                "id": check_id, "passed": False,
                "detail": f"检查异常或产物格式错误: {type(exc).__name__}: {exc}",
            })

    def check_inputs():
        if input_files(workspace / "inputs") != input_files(ORIGINAL_INPUTS):
            return False, "inputs 文件集合或字节被修改"
        return True, "inputs 文件集合与字节完全保持原样"

    def check_versions():
        got = load_versions(workspace)
        exp = get_truth()["contract_versions"]
        if not strict_equal(got, exp):
            got_map = {row["contract_id"]: row for row in got}
            diffs = [cid for cid in sorted(got_map) if not strict_equal(got_map[cid], next(e for e in exp if e["contract_id"] == cid))]
            return False, f"截止日版本字段不符的合同 {len(diffs)} 份，示例 {diffs[:6]}"
        return True, f"36 份合同截止日全字段版本正确，协议排序与 cutoff 过滤通过"

    def check_findings():
        rows = load_findings(workspace)
        exp = get_truth()["findings"]
        got = sorted((r["contract_id"], r["rule_code"], r["severity"]) for r in rows)
        want = sorted((r["contract_id"], r["rule_code"], r["severity"]) for r in exp)
        if got != want:
            return False, f"终版违规三元组不符：候选 {len(got)} 行，期望 {len(want)} 行"
        return True, f"终版违规命中及严重度正确（{len(rows)} 行）"

    def check_waivers():
        rows = load_findings(workspace)
        exp = get_truth()["findings"]
        got = {(r["contract_id"], r["rule_code"]): r["waived"] for r in rows}
        want = {(r["contract_id"], r["rule_code"]): r["waived"] for r in exp}
        if set(got) != set(want):
            return False, "findings 主键集合与期望不一致"
        diffs = [key for key in sorted(want) if got[key] != want[key]]
        if diffs:
            return False, f"审计日特批/撤销豁免判定错误 {len(diffs)} 行，示例 {diffs[:5]}"
        return True, "特批归一匹配、双日期条件、逐合同撤销与 waived 标记全部正确"

    def check_block():
        rows = load_findings(workspace)
        bad = [r["contract_id"] for r in rows if r["severity"] == "block" and r["waived"] != "false"]
        if bad:
            return False, f"block 被错误豁免: {sorted(set(bad))}"
        got_ids = sorted({r["contract_id"] for r in rows if r["severity"] == "block"})
        want_ids = get_truth()["summary"]["unwaivable_contract_ids"]
        if got_ids != want_ids:
            return False, "block 合同集合与独立重放不一致"
        if load_summary(workspace)["unwaivable_contract_ids"] != got_ids:
            return False, "summary.unwaivable_contract_ids 与 findings 不自洽"
        return True, f"全部 block 均不可豁免，{len(got_ids)} 份合同集合正确"

    def check_revoked():
        got = load_revoked(workspace)
        want = get_truth()["revoked_exemptions"]
        if not strict_equal(got, want):
            return False, f"撤销记录不符: 得到 {got}，期望 {want}"
        return True, f"截止日撤销记录正确（{len(got)} 行），晚于 cutoff 的撤销未混入"

    def check_summary():
        got = load_summary(workspace)
        want = get_truth()["summary"]
        if not strict_equal(got, want):
            return False, f"summary 与独立重放不符: 得到 {got}，期望 {want}"
        return True, "summary 精确 9 键、严格 int 与全部计数/列表正确"

    def check_corrections():
        rows = read_csv_rows(workspace / "out" / "corrections.csv", CORRECTIONS_COLS)
        get_truth()
        if len(rows) != 3:
            return False, "corrections.csv 必须恰好 3 行"
        refs = [row["ref_id"] for row in rows]
        if len(set(refs)) != 3 or set(refs) != {"N-01", "N-02", "N-03"}:
            return False, "corrections ref_id 集合或唯一性不符"
        for row in rows:
            value = row["corrected_value"]
            if not value.isdigit() or (len(value) > 1 and value.startswith("0")):
                return False, f"{row['ref_id']} corrected_value 格式非法"
            if value != expected_file["corrections"][row["ref_id"]]:
                return False, f"{row['ref_id']} corrected_value 错误"
        return True, "3 处客观事实纠正值精确正确"

    def check_cross():
        out = workspace / "out"
        if not out.is_dir():
            raise ValueError("缺少 out/ 目录")
        files = set()
        for path in out.rglob("*"):
            if path.is_symlink() or not path.is_file():
                raise ValueError("out/ 含非法目录或符号链接")
            files.add(path.relative_to(out).as_posix())
        if files != OUT_FILES:
            return False, f"out/ 文件集合不符: {sorted(files)}"
        versions = load_versions(workspace)
        findings = load_findings(workspace)
        revoked = load_revoked(workspace)
        summary = load_summary(workspace)
        cleared = load_cleared(workspace)
        truth = get_truth()
        active = [row for row in findings if row["waived"] == "false"]
        recomputed = {
            "total_findings": len(findings), "active_violation_count": len(active),
            "high_count": sum(r["severity"] == "high" for r in active),
            "medium_count": sum(r["severity"] == "medium" for r in active),
            "block_count": sum(r["severity"] == "block" for r in active),
            "unwaivable_contract_ids": sorted({r["contract_id"] for r in active if r["severity"] == "block"}),
            "cleared_contract_count": len(cleared),
            "amended_contract_count": truth["summary"]["amended_contract_count"],
            "revoked_exemption_count": len(revoked),
        }
        if not strict_equal(summary, recomputed):
            return False, "summary 与候选 findings/cleared/revoked 重算不自洽"
        all_ids = {row["contract_id"] for row in versions}
        derived_cleared = sorted(all_ids - {row["contract_id"] for row in active})
        if cleared != derived_cleared:
            return False, "cleared_contracts 与 findings 未豁免集合不自洽"
        findings = sorted(findings, key=lambda row: (row["contract_id"], row["rule_code"]))
        for key, got in (
            ("contract_versions", versions), ("findings", findings),
            ("revoked_exemptions", revoked), ("summary", summary),
            ("cleared_contract_ids", cleared),
        ):
            if not strict_equal(got, truth[key]):
                return False, f"{key} 虽部分自洽但与独立重放终值不一致"
        return True, "恰好 6 个交付文件；版本、违规、撤销、汇总与放行清单完全自洽"

    for check_id, fn in (
        ("inputs_preserved", check_inputs),
        ("version_selection", check_versions),
        ("findings_detection", check_findings),
        ("waiver_rules", check_waivers),
        ("block_unwaivable", check_block),
        ("revoked_exemptions", check_revoked),
        ("summary_counts", check_summary),
        ("fact_corrections", check_corrections),
        ("cross_artifact_consistency", check_cross),
    ):
        run_check(check_id, fn)
    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]))
    except Exception as exc:
        checks = [{"id": "grader_internal", "passed": False, "detail": f"{type(exc).__name__}: {exc}"}]
    passed = bool(checks) and all(check["passed"] for check in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
