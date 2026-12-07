import sys
from pathlib import Path
from io_contract import check, inputs_preserved, main, read_object, read_rows, same


# Independent audit: t1 upgrades auth; unhealthy t2 changes nothing; t3 lacks api2;
# t4 upgrades api+ui atomically; t5 would break api's auth2 dependency.
# t6 is both unhealthy and dependency-invalid, therefore its reason is health.
EXPECTED_VERSIONS = {"api": 2, "auth": 2, "ui": 2}
EXPECTED_AUDIT = {"committed": ["t1", "t4"], "rolled_back": [
    {"id": "t2", "reason": "health"}, {"id": "t3", "reason": "dependency"},
    {"id": "t5", "reason": "dependency"}, {"id": "t6", "reason": "health"}]}


def grade(workspace):
    checks = [check("inputs_preserved", inputs_preserved(workspace, Path(__file__).resolve().parents[1] / "inputs"),
                    "原始服务和事务文件集合及字节保持不变")]
    rows = read_rows(workspace / "out/versions.csv", ["service", "version"], "service", ["version"])
    versions = {key: row["version"] for key, row in rows.items()} if rows is not None else None
    checks.append(check("committed_versions", same(EXPECTED_VERSIONS, versions),
                        "全部服务最终版本对应完整提交／回滚后的状态"))
    audit = read_object(workspace / "out/audit.json")
    checks.append(check("transaction_audit", same(EXPECTED_AUDIT, audit),
                        "提交与回滚列表按执行顺序完整，健康失败优先且没有部分回滚泄漏"))
    source = audit or {}
    ids = source.get("committed")
    rejected = source.get("rolled_back")
    complete = (type(ids) is list and all(type(item) is str for item in ids)
                and type(rejected) is list and all(type(item) is dict and set(item) == {"id", "reason"}
                and type(item["id"]) is str and type(item["reason"]) is str
                and item["reason"] in {"health", "dependency"} for item in rejected))
    all_ids = ids + [item["id"] for item in rejected] if complete else []
    checks.append(check("complete_event_coverage", complete and len(all_ids) == 6 and set(all_ids) == {"t1", "t2", "t3", "t4", "t5", "t6"},
                        "六个事务各有且仅有一个有效提交或回滚结论"))
    return checks


if __name__ == "__main__":
    sys.exit(main(grade, sys.argv[1]))
