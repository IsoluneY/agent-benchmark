import sys
from pathlib import Path
from io_contract import check, identifiers, inputs_preserved, main, read_object, read_rows, same


# Revision 3 fixed fixture: 200 + 15 + 20 - 40 - 10 = 185 cents.
# e2 transfers once; e3's B->C100 transfer fails atomically; e7 is rejected.
# After e8 funds B, redelivered e3 remains ignored because rejection registered it.
EXPECTED_BALANCES = {"A": 75, "B": 110, "C": 0}


def grade(workspace):
    checks = [check("inputs_preserved", inputs_preserved(workspace, Path(__file__).resolve().parents[1] / "inputs"),
                    "输入文件集合与字节保持不变")]
    rows = read_rows(workspace / "out/balances.csv", ["account", "balance_cents"], "account", ["balance_cents"])
    balances = {key: row["balance_cents"] for key, row in rows.items()} if rows is not None else None
    checks.append(check("idempotent_balances", same(EXPECTED_BALANCES, balances),
                        "账户覆盖完整，幂等去重和原子资金判断后的余额正确"))
    obj = read_object(workspace / "out/audit.json")
    audit = obj or {}
    contract = obj is not None and set(obj) == {"rejected", "duplicates", "total_balance_cents"}
    checks.append(check("audit_contract", contract and type(audit.get("total_balance_cents")) is int,
                        "审计对象字段完整，余额总计为JSON整数且无重复键"))
    checks.append(check("duplicate_audit", identifiers(audit.get("duplicates")) == {"e2", "e3"}, "重复事件去重清单为e2和e3，包括先前被拒绝的身份"))
    checks.append(check("rejection_audit", identifiers(audit.get("rejected")) == {"e3", "e7"}, "资金不足拒绝事件为e3和e7"))
    total = audit.get("total_balance_cents")
    checks.append(check("balance_total", type(total) is int and total == 185 and balances is not None and sum(balances.values()) == total,
                        "审计总余额等于CSV余额之和及固定核算结果185分"))
    return checks


if __name__ == "__main__":
    sys.exit(main(grade, sys.argv[1]))
