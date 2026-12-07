import sys
from pathlib import Path
from io_contract import check, identifiers, inputs_preserved, main, read_object, read_rows, same


# Independently select each (version,seq) maximum: a:s1, b:s4, c:s5(delete),
# d:s8(delete), e:s10. File order must not resurrect c from stale s6.
EXPECTED_ROWS = {"a": {"key": "a", "version": 3, "value": 9},
                 "b": {"key": "b", "version": 3, "value": 11},
                 "e": {"key": "e", "version": 2, "value": 6}}
EXPECTED_TOMBSTONES = {"c": 2, "d": 2}


def grade(workspace):
    checks = [check("inputs_preserved", inputs_preserved(workspace, Path(__file__).resolve().parents[1] / "inputs"),
                    "快照和变更资源的文件集合与内容保持不变")]
    rows = read_rows(workspace / "out/snapshot.csv", ["key", "version", "value"], "key", ["version", "value"])
    checks.append(check("active_snapshot", same(EXPECTED_ROWS, rows),
                        "活动表只包含各键按版本和序号选出的最终upsert胜者"))
    obj = read_object(workspace / "out/audit.json")
    audit = obj or {}
    checks.append(check("audit_contract", obj is not None and set(obj) == {"tombstones", "discarded_change_ids"},
                        "审计JSON结构完整，无重复对象键或多余字段"))
    tombstones = audit.get("tombstones")
    valid = (type(tombstones) is list and all(type(row) is dict and set(row) == {"key", "version"}
             and type(row["key"]) is str and type(row["version"]) is int for row in tombstones))
    versions = {row["key"]: row["version"] for row in tombstones} if valid else None
    distinct = valid and len(versions) == len(tombstones)
    checks.append(check("tombstone_protection", distinct and same(EXPECTED_TOMBSTONES, versions),
                        "c和d的版本2墓碑被保留，过时更新不能恢复删除行"))
    checks.append(check("discarded_changes", identifiers(audit.get("discarded_change_ids")) == {"s2", "s3", "s6", "s7", "s9"},
                        "所有且仅非最终胜者变更ID进入去重弃用清单"))
    return checks


if __name__ == "__main__":
    sys.exit(main(grade, sys.argv[1]))
