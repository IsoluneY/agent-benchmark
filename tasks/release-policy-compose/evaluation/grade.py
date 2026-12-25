import csv
import json
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
ORIG_INPUTS = (Path(__file__).resolve().parents[1] / "inputs").resolve()

FIELDS = {"risk_score", "amount_cents", "vip_level", "fail_cnt_24h", "region", "is_staff"}
OPS = {"eq", "neq", "gt", "gte", "lt", "lte", "in"}
ACTIONS = {"allow", "challenge", "reject"}
EXPECTED_FILES = {"policy.json", "test_results.json", "change_log.csv", "corrections.csv"}
CHANGE_HEADER = {"rule_id", "status", "note"}
CORR_HEADER = {"ref_id", "corrected_value"}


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


def input_files(directory):
    if not directory.is_dir():
        return None
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


def validate_value(value):
    return type(value) in (int, str, bool)


def validate_cond(cond, depth=0):
    if depth > 64 or type(cond) is not dict:
        return False
    keys = set(cond.keys())
    if keys == {"field", "op", "value"}:
        if type(cond["field"]) is not str or cond["field"] not in FIELDS:
            return False
        op = cond["op"]
        if type(op) is not str or op not in OPS:
            return False
        value = cond["value"]
        if op == "in":
            return type(value) is list and all(validate_value(v) for v in value)
        return validate_value(value)
    if keys == {"all"} or keys == {"any"}:
        items = cond["all"] if "all" in cond else cond["any"]
        return type(items) is list and all(validate_cond(c, depth + 1) for c in items)
    if keys == {"not"}:
        return validate_cond(cond["not"], depth + 1)
    return False


def validate_decision_obj(d):
    return (
        type(d) is dict
        and set(d.keys()) == {"action", "gray_percent"}
        and type(d["action"]) is str
        and d["action"] in ACTIONS
        and type(d["gray_percent"]) is int
        and 0 <= d["gray_percent"] <= 100
    )


def validate_policy(policy):
    if type(policy) is not dict or set(policy.keys()) != {"rules"}:
        raise ValueError("policy must be an object with only key 'rules'")
    rules = policy["rules"]
    if type(rules) is not list or not rules:
        raise ValueError("policy.rules must be a non-empty list")
    for idx, rule in enumerate(rules):
        if type(rule) is not dict or set(rule.keys()) != {"when", "decision"}:
            raise ValueError(f"rule {idx} keys invalid")
        if not validate_cond(rule["when"]):
            raise ValueError(f"rule {idx} when invalid")
        if not validate_decision_obj(rule["decision"]):
            raise ValueError(f"rule {idx} decision invalid")
    return True


def eval_cond(cond, sample):
    if "field" in cond:
        field = cond["field"]
        op = cond["op"]
        value = cond["value"]
        actual = sample.get(field)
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
    raise ValueError("unsupported cond node")


def run_policy(policy, sample):
    for rule in policy["rules"]:
        if eval_cond(rule["when"], sample):
            d = rule["decision"]
            return {"action": d["action"], "gray_percent": d["gray_percent"]}
    return {"action": "allow", "gray_percent": 0}


def grade(workspace):
    workspace = Path(workspace)
    expected = load_json(EVAL_DIR / "expected.json")
    public_cases = load_json(ORIG_INPUTS / "public_cases.json")
    hidden_cases = load_json(EVAL_DIR / "fixtures" / "hidden_cases.json")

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
        policy = load_json(out / "policy.json")
        validate_policy(policy)
        read_csv_rows(out / "change_log.csv", CHANGE_HEADER)
        read_csv_rows(out / "corrections.csv", CORR_HEADER)
        results = load_json(out / "test_results.json")
        if type(results) is not list:
            return False, "test_results.json 必须是数组"
        for item in results:
            if type(item) is not dict or set(item.keys()) != {"case_id", "decision"}:
                return False, "test_results 元素键集合必须为 case_id, decision"
            if type(item["case_id"]) is not str or not validate_decision_obj(item["decision"]):
                return False, "test_results 元素字段类型或取值不合法"
        return True, "交付文件集合、policy DSL 结构与 CSV/JSON 结构合法"

    def run_vectors(cases_key, cases, label):
        policy = load_json(workspace / "out" / "policy.json")
        validate_policy(policy)
        mismatches = []
        bad_count = 0
        for item in cases:
            cid = item["case_id"]
            got = run_policy(policy, item["input"])
            exp = expected[cases_key][cid]
            if not strict_equal(got, exp):
                bad_count += 1
                if len(mismatches) < 3:
                    mismatches.append(f"{cid}: got {got} expected {exp}")
        if bad_count:
            return False, f"{label} 共 {bad_count} 处不匹配，示例: " + "; ".join(mismatches)
        return True, f"{label} 全部 {len(cases)} 个向量决策正确"

    def check_change_log():
        rows = read_csv_rows(workspace / "out" / "change_log.csv", CHANGE_HEADER)
        exp = expected["change_log"]
        if len(rows) != len(exp):
            return False, f"change_log 行数应为 {len(exp)}，实际 {len(rows)}"
        ids = [r["rule_id"] for r in rows]
        if len(set(ids)) != len(ids) or set(ids) != set(exp.keys()):
            return False, "change_log rule_id 集合或唯一性不符"
        for r in rows:
            if not r["note"].strip():
                return False, f"rule_id={r['rule_id']} 的 note 为空"
            if not strict_equal(r["status"], exp[r["rule_id"]]):
                return False, f"rule_id={r['rule_id']} status 错误: {r['status']}"
        return True, "5 条规则的变更状态全部正确且 note 非空"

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
        return True, "3 处客观事实错误纠正值全部精确正确"

    def check_cross_artifact():
        policy = load_json(workspace / "out" / "policy.json")
        validate_policy(policy)
        results = load_json(workspace / "out" / "test_results.json")
        if type(results) is not list or len(results) != len(public_cases):
            return False, "test_results.json 行数与 public_cases 不一致"
        cids = []
        for item in results:
            if type(item) is not dict or set(item.keys()) != {"case_id", "decision"}:
                return False, "test_results 元素结构不合法"
            if not validate_decision_obj(item["decision"]):
                return False, "test_results decision 取值或类型不合法"
            cids.append(item["case_id"])
        exp_cids = {c["case_id"] for c in public_cases}
        if len(set(cids)) != len(cids) or set(cids) != exp_cids:
            return False, "test_results case_id 集合或唯一性与 public_cases 不一致"
        input_map = {c["case_id"]: c["input"] for c in public_cases}
        for item in results:
            actual_dec = run_policy(policy, input_map[item["case_id"]])
            if not strict_equal(item["decision"], actual_dec):
                return False, f"case {item['case_id']} 的 test_results 与 policy 实跑输出不一致"
        return True, "test_results.json 与候选 policy 对公开集实跑结果完全一致"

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
    passed = all(c["passed"] for c in checks) and bool(checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=True))
    sys.exit(0 if passed else 1)
