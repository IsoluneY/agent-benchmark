import csv
import json
import sys
from pathlib import Path


RULE_CODES = (
    "payment_days",
    "prepay_ratio",
    "penalty_cap",
    "auto_renew",
    "warranty",
    "data_export",
)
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


def solve(workspace, waive_block=False):
    workspace = Path(workspace)
    inputs = workspace / "inputs"
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)

    suppliers = load_csv(inputs / "suppliers.csv")
    known_codes = {norm_code(row["credit_code"]) for row in suppliers}
    contracts = load_csv(inputs / "contracts.csv")
    exemptions = load_csv(inputs / "exemptions.csv")

    # Correct conversions from N-01/N-02/N-03 main text and objective conversion laws:
    # 30% = 3000 bp, 10% = 1000 bp, 60 days = 60 * 24 hours.
    prepay_limit_bp = 30 * 100
    penalty_limit_bp = 10 * 100
    notice_limit_hours = 60 * 24

    by_pair = {}
    for ex in exemptions:
        key = (norm_code(ex["credit_code"]), ex["rule_code"].strip())
        by_pair.setdefault(key, []).append(ex["valid_until_date"].strip())

    findings = []
    all_contract_ids = []
    for row in contracts:
        cid = row["contract_id"].strip()
        all_contract_ids.append(cid)
        cc = norm_code(row["supplier_credit_code"])
        if cc not in known_codes:
            raise ValueError(f"未知供应商信用代码: {cc}")
        sign_date = row["sign_date"].strip()

        hits = []
        if int(row["payment_days"]) < 30:
            hits.append(("payment_days", "high"))
        if int(row["prepay_bp"]) > prepay_limit_bp:
            hits.append(("prepay_ratio", "high"))
        if int(row["penalty_cap_bp"]) < penalty_limit_bp:
            hits.append(("penalty_cap", "high"))
        if row["auto_renew"].strip() == "true" and int(row["renew_notice_hours"]) < notice_limit_hours:
            hits.append(("auto_renew", "medium"))
        if int(row["warranty_months"]) < 12:
            hits.append(("warranty", "medium"))
        if row["data_cross_border"].strip() == "true" and row["scc_filing_no"].strip() == "":
            hits.append(("data_export", "block"))

        for rule_code, severity in hits:
            can_waive = severity != "block" or waive_block
            valid_untils = by_pair.get((cc, rule_code), [])
            waived = bool(can_waive and any(vu >= sign_date for vu in valid_untils))
            findings.append({
                "contract_id": cid,
                "rule_code": rule_code,
                "severity": severity,
                "waived": "true" if waived else "false",
            })

    findings.sort(key=lambda r: (r["contract_id"], r["rule_code"]))

    write_csv(
        out / "findings.csv",
        ["contract_id", "rule_code", "severity", "waived"],
        [(r["contract_id"], r["rule_code"], r["severity"], r["waived"]) for r in findings],
    )

    unwaived = [r for r in findings if r["waived"] == "false"]
    unwaivable_ids = sorted({r["contract_id"] for r in unwaived if r["severity"] == "block"})
    active_contracts = {r["contract_id"] for r in unwaived}
    cleared_ids = sorted(set(all_contract_ids) - active_contracts)

    summary = {
        "total_findings": len(findings),
        "active_violation_count": len(unwaived),
        "high_count": sum(1 for r in unwaived if r["severity"] == "high"),
        "medium_count": sum(1 for r in unwaived if r["severity"] == "medium"),
        "block_count": sum(1 for r in unwaived if r["severity"] == "block"),
        "unwaivable_contract_ids": unwaivable_ids,
        "cleared_contract_count": len(cleared_ids),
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


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
