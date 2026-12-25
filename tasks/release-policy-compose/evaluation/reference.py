import csv
import json
import sys
from pathlib import Path


def leaf(field, op, value):
    return {"field": field, "op": op, "value": value}


def build_policy():
    reject_cond = {
        "any": [
            leaf("risk_score", "gte", 80),
            leaf("fail_cnt_24h", "gte", 3),
        ]
    }
    challenge_base = {
        "all": [
            leaf("risk_score", "gte", 50),
            leaf("risk_score", "lt", 80),
            leaf("amount_cents", "gte", 50000),
        ]
    }
    vip_exempt = {
        "all": [
            leaf("vip_level", "gte", 3),
            leaf("amount_cents", "lt", 200000),
        ]
    }
    is_challenge = {"all": [challenge_base, {"not": vip_exempt}]}
    is_staff = leaf("is_staff", "eq", True)
    in_gray_region = leaf("region", "in", ["华东", "华南"])

    def dec(action, gray):
        return {"action": action, "gray_percent": gray}

    rules = [
        {"when": reject_cond, "decision": dec("reject", 0)},
        {"when": {"all": [is_challenge, is_staff]}, "decision": dec("challenge", 0)},
        {"when": {"all": [is_challenge, in_gray_region]}, "decision": dec("challenge", 50)},
        {"when": is_challenge, "decision": dec("challenge", 0)},
        {"when": {"all": [{"not": is_challenge}, is_staff]}, "decision": dec("allow", 0)},
        {"when": {"all": [{"not": is_challenge}, in_gray_region]}, "decision": dec("allow", 50)},
        {"when": {"not": is_challenge}, "decision": dec("allow", 0)},
    ]
    return {"rules": rules}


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
        raise ValueError(f"unknown op: {op}")
    if "all" in cond:
        return all(eval_cond(c, sample) for c in cond["all"])
    if "any" in cond:
        return any(eval_cond(c, sample) for c in cond["any"])
    if "not" in cond:
        return not eval_cond(cond["not"], sample)
    raise ValueError(f"invalid cond: {cond}")


def run_policy(policy, sample):
    for rule in policy["rules"]:
        if eval_cond(rule["when"], sample):
            d = rule["decision"]
            return {"action": d["action"], "gray_percent": d["gray_percent"]}
    return {"action": "allow", "gray_percent": 0}


def wrong_test_results_decision(sample):
    """Deliberately obsolete rule used only by negative mode: VIP>=3 unconditionally bypasses challenge."""
    if sample["risk_score"] >= 80 or sample["fail_cnt_24h"] >= 3:
        action = "reject"
    elif 50 <= sample["risk_score"] < 80 and sample["amount_cents"] >= 50000 and sample["vip_level"] < 3:
        action = "challenge"
    else:
        action = "allow"
    if action == "reject" or sample["is_staff"]:
        gray = 0
    elif sample["region"] in ("华东", "华南"):
        gray = 50
    else:
        gray = 0
    return {"action": action, "gray_percent": gray}


CHANGE_LOG = [
    ("R_RISK_80", "kept", "risk_score>=80 拦截条款终态维持不变"),
    ("R_MID_CHALLENGE", "kept", "50<=risk_score<80 且金额达 500 元门槛进挑战，主文参数未变"),
    ("R_VIP_UNCONDITIONAL", "modified", "VIP>=3 豁免增加单笔金额上限约束，不再无条件豁免"),
    ("R_NO_GRAY", "repealed", "全量 gray=0 被华东/华南灰度分流条款取代，不再生效"),
    ("R_STAFF_SAME_AS_USER", "repealed", "员工与用户相同灰度规则整体废止，被员工固定 gray=0 规则替代"),
]

CORRECTIONS = [("N-01", "50000"), ("N-02", "50"), ("N-03", "200000")]


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def solve(workspace, test_results_mode="normal"):
    workspace = Path(workspace)
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)
    public_cases = json.loads((workspace / "inputs" / "public_cases.json").read_text(encoding="utf-8"))

    policy = build_policy()
    (out / "policy.json").write_text(json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    results = []
    for item in public_cases:
        sample = item["input"]
        if test_results_mode == "normal":
            decision = run_policy(policy, sample)
        elif test_results_mode == "vip_unconditional":
            decision = wrong_test_results_decision(sample)
        else:
            raise ValueError(f"unknown test_results_mode: {test_results_mode}")
        results.append({"case_id": item["case_id"], "decision": decision})

    (out / "test_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(out / "change_log.csv", ["rule_id", "status", "note"], CHANGE_LOG)
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
