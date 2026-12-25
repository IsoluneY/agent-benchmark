import csv
import json
import sys
from pathlib import Path


EVAL_DIR = Path(__file__).resolve().parent
ORIG_INPUTS = (Path(__file__).resolve().parents[1] / "inputs").resolve()
FIELDS = {
    "risk_score", "amount_cents", "vip_level", "fail_cnt_24h", "region", "is_staff",
    "device_risk", "refund_rate_bp", "merchant_tier", "hour_utc",
}
OPS = {"eq", "neq", "gt", "gte", "lt", "lte", "in"}
ACTIONS = {"allow", "challenge", "reject"}
QUEUES = {"standard", "priority", "manual"}
EXPECTED_FILES = {"policy.json", "test_results.json", "change_log.csv", "corrections.csv"}
CHANGE_HEADER = {"rule_id", "status", "note"}
CORR_HEADER = {"ref_id", "corrected_value"}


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
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def read_csv_rows(path, expected_header):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        raw = list(csv.reader(handle, strict=True))
    if not raw:
        raise ValueError("CSV is empty")
    header = raw[0]
    if len(header) != len(set(header)) or set(header) != expected_header:
        raise ValueError(f"CSV header mismatch: {header}")
    rows = []
    for row in raw[1:]:
        if len(row) != len(header):
            raise ValueError("CSV row column count mismatch")
        rows.append(dict(zip(header, row)))
    return rows


def input_files(directory):
    if not directory.is_dir():
        raise ValueError("inputs directory missing")
    files = {}
    for path in directory.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"symlink not allowed: {path}")
        if path.is_file():
            files[path.relative_to(directory).as_posix()] = path.read_bytes()
    return files


def validate_scalar(value):
    return type(value) in (int, str, bool)


def validate_cond(cond, depth=0):
    if depth > 64 or type(cond) is not dict:
        return False
    keys = set(cond)
    if keys == {"field", "op", "value"}:
        if type(cond["field"]) is not str or cond["field"] not in FIELDS:
            return False
        op = cond["op"]
        if type(op) is not str or op not in OPS:
            return False
        value = cond["value"]
        if op == "in":
            return type(value) is list and all(validate_scalar(v) for v in value)
        return validate_scalar(value)
    if keys in ({"all"}, {"any"}):
        items = cond["all"] if "all" in cond else cond["any"]
        return type(items) is list and all(validate_cond(c, depth + 1) for c in items)
    if keys == {"not"}:
        return validate_cond(cond["not"], depth + 1)
    return False


def validate_decision_obj(value):
    return (
        type(value) is dict
        and set(value) == {"action", "gray_percent", "fee_bp", "queue"}
        and type(value["action"]) is str and value["action"] in ACTIONS
        and type(value["gray_percent"]) is int and 0 <= value["gray_percent"] <= 100
        and type(value["fee_bp"]) is int and 0 <= value["fee_bp"] <= 10000
        and type(value["queue"]) is str and value["queue"] in QUEUES
    )


def validate_policy(policy):
    if type(policy) is not dict or set(policy) != {"rules"}:
        raise ValueError("policy must contain only rules")
    rules = policy["rules"]
    if type(rules) is not list or not rules:
        raise ValueError("policy.rules must be non-empty list")
    for index, rule in enumerate(rules):
        if type(rule) is not dict or set(rule) != {"when", "decision"}:
            raise ValueError(f"rule {index} keys invalid")
        if not validate_cond(rule["when"]):
            raise ValueError(f"rule {index} condition invalid")
        if not validate_decision_obj(rule["decision"]):
            raise ValueError(f"rule {index} decision invalid")
    return True


def eval_cond(cond, sample):
    if "field" in cond:
        actual = sample.get(cond["field"])
        op = cond["op"]
        value = cond["value"]
        if op == "in":
            return any(type(v) is type(actual) and v == actual for v in value)
        if type(value) is not type(actual):
            return False
        if op == "eq":
            return actual == value
        if op == "neq":
            return actual != value
        if op == "gt":
            return actual > value
        if op == "gte":
            return actual >= value
        if op == "lt":
            return actual < value
        if op == "lte":
            return actual <= value
        return False
    if "all" in cond:
        return all(eval_cond(c, sample) for c in cond["all"])
    if "any" in cond:
        return any(eval_cond(c, sample) for c in cond["any"])
    if "not" in cond:
        return not eval_cond(cond["not"], sample)
    raise ValueError("unsupported condition")


def run_policy(policy, sample):
    for rule in policy["rules"]:
        if eval_cond(rule["when"], sample):
            return dict(rule["decision"])
    return {"action": "allow", "gray_percent": 0, "fee_bp": 25, "queue": "standard"}


def business_decision(sample):
    """Independent terminal-state implementation used as grading truth."""
    if (
        sample["risk_score"] >= 80
        or sample["fail_cnt_24h"] >= 3
        or sample["device_risk"] == "high"
    ):
        return {"action": "reject", "gray_percent": 0, "fee_bp": 25, "queue": "manual"}
    challenge = (
        50 <= sample["risk_score"] < 80
        and sample["amount_cents"] >= 50000
        and not (sample["vip_level"] >= 3 and sample["amount_cents"] < 200000)
    )
    action = "challenge" if challenge else "allow"
    fee = 25 + (10 if 0 <= sample["hour_utc"] < 6 else 0)
    fee -= 5 if sample["merchant_tier"] == 1 else 0
    if sample["refund_rate_bp"] >= 500:
        queue = "manual"
    elif sample["vip_level"] >= 4 and action == "allow":
        queue = "priority"
    else:
        queue = "standard"
    gray = 0 if sample["is_staff"] else (50 if sample["region"] in {"华东", "华南"} else 0)
    return {"action": action, "gray_percent": gray, "fee_bp": fee, "queue": queue}


def grade(workspace):
    workspace = Path(workspace)
    expected = load_json(EVAL_DIR / "expected.json")
    public_cases = load_json(ORIG_INPUTS / "public_cases.json")
    hidden_cases = load_json(EVAL_DIR / "fixtures" / "hidden_cases.json")
    checks = []

    def run_check(check_id, fn):
        try:
            ok, detail = fn()
            checks.append({"id": check_id, "passed": bool(ok), "detail": str(detail)})
        except Exception as exc:
            checks.append({
                "id": check_id,
                "passed": False,
                "detail": f"{type(exc).__name__}: {exc}",
            })

    def check_inputs_preserved():
        if input_files(workspace / "inputs") != input_files(ORIG_INPUTS):
            return False, "workspace/inputs 文件集合或字节与原题不一致"
        return True, "inputs/ 文件集合与字节保持原样"

    def check_deliverable_schema():
        out = workspace / "out"
        if not out.is_dir():
            return False, "缺少 out/ 目录"
        files = set()
        for path in out.rglob("*"):
            if path.is_symlink() or not path.is_file():
                return False, f"out/ 含非法文件或目录: {path}"
            files.add(path.relative_to(out).as_posix())
        if files != EXPECTED_FILES:
            return False, f"out/ 文件集合不符: {sorted(files)}"
        policy = load_json(out / "policy.json")
        validate_policy(policy)
        read_csv_rows(out / "change_log.csv", CHANGE_HEADER)
        read_csv_rows(out / "corrections.csv", CORR_HEADER)
        results = load_json(out / "test_results.json")
        if type(results) is not list:
            return False, "test_results.json 必须是数组"
        for item in results:
            if type(item) is not dict or set(item) != {"case_id", "decision"}:
                return False, "test_results 元素键集合不符"
            if type(item["case_id"]) is not str or not validate_decision_obj(item["decision"]):
                return False, "test_results case_id 或 decision 类型/取值不合法"
        return True, "四文件集合、四输出 DSL 与 CSV/JSON schema 全部合法"

    def run_vectors(cases_key, cases, label):
        policy = load_json(workspace / "out" / "policy.json")
        validate_policy(policy)
        mismatches = []
        for item in cases:
            cid = item["case_id"]
            truth = business_decision(item["input"])
            if not strict_equal(expected[cases_key][cid], truth):
                raise ValueError(f"可信期望与独立业务复算不一致: {cid}")
            got = run_policy(policy, item["input"])
            if not strict_equal(got, truth):
                mismatches.append(f"{cid}: got {got} expected {truth}")
        if mismatches:
            return False, f"{label} {len(mismatches)} 处不匹配，示例: " + "; ".join(mismatches[:3])
        return True, f"{label} 全部 {len(cases)} 个四字段决策与独立业务复算一致"

    def check_change_log():
        rows = read_csv_rows(workspace / "out" / "change_log.csv", CHANGE_HEADER)
        exp = expected["change_log"]
        if len(rows) != len(exp):
            return False, f"change_log 应为 {len(exp)} 行，实际 {len(rows)}"
        ids = [row["rule_id"] for row in rows]
        if len(set(ids)) != len(ids) or set(ids) != set(exp):
            return False, "change_log rule_id 集合或唯一性不符"
        for row in rows:
            if not row["note"].strip():
                return False, f"{row['rule_id']} note 为空"
            if row["status"] not in {"kept", "modified", "repealed"}:
                return False, f"{row['rule_id']} status 枚举非法"
            if not strict_equal(row["status"], exp[row["rule_id"]]):
                return False, f"{row['rule_id']} status 错误: {row['status']}"
        return True, "8 条 A 原文规则状态全部正确且 note 非空"

    def check_corrections():
        rows = read_csv_rows(workspace / "out" / "corrections.csv", CORR_HEADER)
        exp = expected["corrections"]
        if len(rows) != 3:
            return False, f"corrections.csv 必须 3 行，实际 {len(rows)}"
        ids = [row["ref_id"] for row in rows]
        if len(set(ids)) != 3 or set(ids) != set(exp):
            return False, "corrections ref_id 集合或唯一性不符"
        for row in rows:
            value = row["corrected_value"]
            if not value.isdigit() or (len(value) > 1 and value.startswith("0")):
                return False, f"{row['ref_id']} corrected_value 格式非法: {value!r}"
            if not strict_equal(value, exp[row["ref_id"]]):
                return False, f"{row['ref_id']} corrected_value 错误: {value}"
        return True, "3 处客观事实纠正值精确正确"

    def check_cross_artifact():
        policy = load_json(workspace / "out" / "policy.json")
        validate_policy(policy)
        results = load_json(workspace / "out" / "test_results.json")
        if type(results) is not list or len(results) != len(public_cases):
            return False, "test_results 行数与公开集不一致"
        cids = []
        for item in results:
            if type(item) is not dict or set(item) != {"case_id", "decision"}:
                return False, "test_results 元素结构不合法"
            if type(item["case_id"]) is not str or not validate_decision_obj(item["decision"]):
                return False, "test_results decision 不合法"
            cids.append(item["case_id"])
        expected_cids = {case["case_id"] for case in public_cases}
        if len(set(cids)) != len(cids) or set(cids) != expected_cids:
            return False, "test_results case_id 集合或唯一性不符"
        input_map = {case["case_id"]: case["input"] for case in public_cases}
        for item in results:
            actual = run_policy(policy, input_map[item["case_id"]])
            if not strict_equal(item["decision"], actual):
                return False, f"case {item['case_id']} 的 test_results 与 policy 实跑输出不一致"
        return True, "60 条 test_results 与候选 policy 实跑结果完全一致"

    run_check("inputs_preserved", check_inputs_preserved)
    run_check("deliverable_schema", check_deliverable_schema)
    run_check("policy_public_vectors", lambda: run_vectors("public_expected", public_cases, "公开向量"))
    run_check("policy_hidden_vectors", lambda: run_vectors("hidden_expected", hidden_cases, "隐藏向量"))
    run_check("change_log_status", check_change_log)
    run_check("fact_corrections", check_corrections)
    run_check("cross_artifact_consistency", check_cross_artifact)
    return checks


if __name__ == "__main__":
    try:
        checks = grade(Path(sys.argv[1]))
    except Exception as exc:
        checks = [{"id": "grader_internal", "passed": False, "detail": f"{type(exc).__name__}: {exc}"}]
    passed = bool(checks) and all(check["passed"] for check in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
