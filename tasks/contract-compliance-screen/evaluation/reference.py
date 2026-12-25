import csv
import json
import sys
from pathlib import Path


AUDIT_CUTOFF = "2026-12-15"
RULE_CODES = (
    "payment_days",
    "prepay_ratio",
    "penalty_cap",
    "auto_renew",
    "warranty",
    "data_export",
)
INT_FIELDS = {
    "payment_days",
    "prepay_bp",
    "penalty_cap_bp",
    "renew_notice_hours",
    "warranty_months",
}
BOOL_FIELDS = {"auto_renew", "data_cross_border"}
VERSION_FIELDS = [
    "payment_days",
    "prepay_bp",
    "penalty_cap_bp",
    "auto_renew",
    "renew_notice_hours",
    "warranty_months",
    "data_cross_border",
    "scc_filing_no",
]
AMENDABLE_FIELDS = set(VERSION_FIELDS)
CORRECTIONS = {"N-01": "3000", "N-02": "1000", "N-03": "1440"}


def norm_code(value):
    return value.strip().upper()


def load_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def parse_field(field, value):
    value = value.strip()
    if field in INT_FIELDS:
        return str(int(value))
    if field in BOOL_FIELDS:
        if value not in {"true", "false"}:
            raise ValueError(f"非法布尔字段值: {field}={value!r}")
        return value
    if field == "scc_filing_no":
        return value
    raise ValueError(f"不可修订字段: {field}")


def replay(contracts, amendments, version_order="effective_date"):
    versions = {}
    revoked_by_contract = {}
    revoked_rows = []
    amended_ids = set()
    eligible = [a for a in amendments if a["effective_date"].strip() <= AUDIT_CUTOFF]
    if version_order == "effective_date":
        eligible.sort(key=lambda a: (
            a["effective_date"].strip(), a["sign_date"].strip(), a["amendment_id"].strip()
        ))
    elif version_order == "sign_date":
        eligible.sort(key=lambda a: (
            a["sign_date"].strip(), a["effective_date"].strip(), a["amendment_id"].strip()
        ))
    else:
        raise ValueError(f"未知版本排序模式: {version_order}")

    by_contract = {}
    for amendment in eligible:
        by_contract.setdefault(amendment["contract_id"].strip(), []).append(amendment)

    for original in contracts:
        cid = original["contract_id"].strip()
        version = {field: parse_field(field, original[field]) for field in VERSION_FIELDS}
        revoked = set()
        for amendment in by_contract.get(cid, []):
            field = amendment["field"].strip()
            new_value = amendment["new_value"]
            if field == "exemption_revoke":
                exemption_id = new_value.strip()
                revoked.add(exemption_id)
                revoked_rows.append({
                    "contract_id": cid,
                    "exemption_id": exemption_id,
                    "revoked_effective_date": amendment["effective_date"].strip(),
                })
            elif field in AMENDABLE_FIELDS:
                version[field] = parse_field(field, new_value)
                amended_ids.add(cid)
            else:
                raise ValueError(f"未知补充协议字段: {field}")
        versions[cid] = version
        revoked_by_contract[cid] = revoked

    revoked_rows.sort(key=lambda r: (r["contract_id"], r["exemption_id"]))
    return versions, revoked_by_contract, revoked_rows, amended_ids


def detect_hits(version):
    hits = []
    if int(version["payment_days"]) < 30:
        hits.append(("payment_days", "high"))
    if int(version["prepay_bp"]) > 30 * 100:
        hits.append(("prepay_ratio", "high"))
    if int(version["penalty_cap_bp"]) < 10 * 100:
        hits.append(("penalty_cap", "high"))
    if version["auto_renew"] == "true" and int(version["renew_notice_hours"]) < 60 * 24:
        hits.append(("auto_renew", "medium"))
    if int(version["warranty_months"]) < 12:
        hits.append(("warranty", "medium"))
    if version["data_cross_border"] == "true" and version["scc_filing_no"].strip() == "":
        hits.append(("data_export", "block"))
    return hits


def solve(workspace, version_order="effective_date"):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    suppliers = load_csv(inputs / "suppliers.csv")
    known_codes = {norm_code(row["credit_code"]) for row in suppliers}
    contracts = load_csv(inputs / "contracts.csv")
    amendments = load_csv(inputs / "amendments.csv")
    exemptions = load_csv(inputs / "exemptions.csv")
    versions, revoked_by_contract, revoked_rows, amended_ids = replay(
        contracts, amendments, version_order=version_order
    )

    findings = []
    all_contract_ids = []
    for original in contracts:
        cid = original["contract_id"].strip()
        all_contract_ids.append(cid)
        credit_code = norm_code(original["supplier_credit_code"])
        if credit_code not in known_codes:
            raise ValueError(f"未知供应商信用代码: {credit_code}")
        sign_date = original["sign_date"].strip()
        for rule_code, severity in detect_hits(versions[cid]):
            waived = False
            if severity != "block":
                for exemption in exemptions:
                    if exemption["exemption_id"].strip() in revoked_by_contract[cid]:
                        continue
                    if norm_code(exemption["credit_code"]) != credit_code:
                        continue
                    if exemption["rule_code"].strip() != rule_code:
                        continue
                    valid_from = exemption["valid_from_date"].strip()
                    valid_until = exemption["valid_until_date"].strip()
                    if valid_from <= AUDIT_CUTOFF <= valid_until and sign_date <= valid_until:
                        waived = True
                        break
            findings.append({
                "contract_id": cid,
                "rule_code": rule_code,
                "severity": severity,
                "waived": "true" if waived else "false",
            })

    findings.sort(key=lambda r: (r["contract_id"], r["rule_code"]))
    version_rows = []
    for cid in sorted(versions):
        version_rows.append({"contract_id": cid, **versions[cid]})
    write_csv(
        out / "contract_versions.csv",
        ["contract_id", *VERSION_FIELDS],
        [[row[field] for field in ["contract_id", *VERSION_FIELDS]] for row in version_rows],
    )
    write_csv(
        out / "findings.csv",
        ["contract_id", "rule_code", "severity", "waived"],
        [(r["contract_id"], r["rule_code"], r["severity"], r["waived"]) for r in findings],
    )
    write_csv(
        out / "revoked_exemptions.csv",
        ["contract_id", "exemption_id", "revoked_effective_date"],
        [(r["contract_id"], r["exemption_id"], r["revoked_effective_date"]) for r in revoked_rows],
    )

    unwaived = [r for r in findings if r["waived"] == "false"]
    unwaivable_ids = sorted({r["contract_id"] for r in unwaived if r["severity"] == "block"})
    cleared_ids = sorted(set(all_contract_ids) - {r["contract_id"] for r in unwaived})
    summary = {
        "total_findings": len(findings),
        "active_violation_count": len(unwaived),
        "high_count": sum(1 for r in unwaived if r["severity"] == "high"),
        "medium_count": sum(1 for r in unwaived if r["severity"] == "medium"),
        "block_count": sum(1 for r in unwaived if r["severity"] == "block"),
        "unwaivable_contract_ids": unwaivable_ids,
        "cleared_contract_count": len(cleared_ids),
        "amended_contract_count": len(amended_ids),
        "revoked_exemption_count": len(revoked_rows),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(out / "cleared_contracts.csv", ["contract_id"], [(cid,) for cid in cleared_ids])
    write_csv(
        out / "corrections.csv",
        ["ref_id", "corrected_value"],
        [(ref, CORRECTIONS[ref]) for ref in ("N-01", "N-02", "N-03")],
    )
    return {
        "contract_versions": version_rows,
        "findings": findings,
        "revoked_exemptions": revoked_rows,
        "summary": summary,
        "cleared_contract_ids": cleared_ids,
        "corrections": CORRECTIONS,
    }


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
