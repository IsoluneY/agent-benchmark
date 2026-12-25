import csv
import json
import sys
from pathlib import Path


def leaf(field, op, value):
    return {"field": field, "op": op, "value": value}


def conjunction(*conditions):
    return {"all": list(conditions)}


def decision(action, gray, fee, queue):
    return {"action": action, "gray_percent": gray, "fee_bp": fee, "queue": queue}


def build_policy():
    reject_cond = {"any": [
        leaf("risk_score", "gte", 80),
        leaf("fail_cnt_24h", "gte", 3),
        leaf("device_risk", "eq", "high"),
    ]}
    challenge_base = conjunction(
        leaf("risk_score", "gte", 50),
        leaf("risk_score", "lt", 80),
        leaf("amount_cents", "gte", 50000),
    )
    vip_exempt = conjunction(
        leaf("vip_level", "gte", 3),
        leaf("amount_cents", "lt", 200000),
    )
    is_challenge = conjunction(challenge_base, {"not": vip_exempt})
    night = conjunction(leaf("hour_utc", "gte", 0), leaf("hour_utc", "lt", 6))
    tier_one = leaf("merchant_tier", "eq", 1)
    manual = leaf("refund_rate_bp", "gte", 500)
    gray_fifty = conjunction(
        {"not": leaf("is_staff", "eq", True)},
        leaf("region", "in", ["华东", "华南"]),
    )

    rules = [{"when": reject_cond, "decision": decision("reject", 0, 25, "manual")}]
    for action, action_cond in (("challenge", is_challenge), ("allow", {"not": is_challenge})):
        for is_night, hour_cond in ((True, night), (False, {"not": night})):
            for is_tier_one, tier_cond in ((True, tier_one), (False, {"not": tier_one})):
                fee = 25 + (10 if is_night else 0) - (5 if is_tier_one else 0)
                for gray, gray_cond in ((50, gray_fifty), (0, {"not": gray_fifty})):
                    queue_branches = [("manual", manual)]
                    if action == "allow":
                        queue_branches.append((
                            "priority",
                            conjunction({"not": manual}, leaf("vip_level", "gte", 4)),
                        ))
                    queue_branches.append((
                        "standard",
                        {"not": manual} if action == "challenge" else conjunction(
                            {"not": manual}, {"not": leaf("vip_level", "gte", 4)}
                        ),
                    ))
                    for queue, queue_cond in queue_branches:
                        rules.append({
                            "when": conjunction(action_cond, hour_cond, tier_cond, gray_cond, queue_cond),
                            "decision": decision(action, gray, fee, queue),
                        })
    return {"rules": rules}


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
            return dict(rule["decision"])
    return decision("allow", 0, 25, "standard")


def obsolete_public_decision(sample):
    """Negative-only public results: ignore D's device_risk=high reject."""
    if sample["risk_score"] >= 80 or sample["fail_cnt_24h"] >= 3:
        return decision("reject", 0, 25, "manual")
    base = 50 <= sample["risk_score"] < 80 and sample["amount_cents"] >= 50000
    exempt = sample["vip_level"] >= 3 and sample["amount_cents"] < 200000
    action = "challenge" if base and not exempt else "allow"
    fee = 25
    if 0 <= sample["hour_utc"] < 6:
        fee += 10
    if sample["merchant_tier"] == 1:
        fee -= 5
    if sample["refund_rate_bp"] >= 500:
        queue = "manual"
    elif sample["vip_level"] >= 4 and action == "allow":
        queue = "priority"
    else:
        queue = "standard"
    if sample["is_staff"]:
        gray = 0
    elif sample["region"] in {"华东", "华南"}:
        gray = 50
    else:
        gray = 0
    return decision(action, gray, fee, queue)


CHANGE_LOG = [
    ("R_RISK_80", "kept", "风险分达到 80 的拦截及零灰度终态保持"),
    ("R_MID_CHALLENGE", "kept", "中分大额挑战主体与主文门槛保持"),
    ("R_VIP_UNCONDITIONAL", "modified", "VIP 豁免主体保留但追加金额上限"),
    ("R_NO_GRAY", "repealed", "全量零灰度被地区灰度条款替代"),
    ("R_STAFF_SAME_AS_USER", "repealed", "员工与用户相同灰度被员工恒零规则替代"),
    ("R_FEE_FLAT_30", "repealed", "固定 30 费率被基础费率及夜间等级动态修正替代"),
    ("R_QUEUE_ALL_STANDARD", "repealed", "全量标准队列被人工与优先队列规则替代"),
    ("R_DEVICE_IGNORE", "repealed", "忽略设备风险被高风险设备直接拦截替代"),
]
CORRECTIONS = [("N-01", "50000"), ("N-02", "50"), ("N-03", "200000")]


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def solve(workspace, test_results_mode="normal"):
    workspace = Path(workspace)
    out = workspace / "out"
    out.mkdir(parents=True, exist_ok=True)
    public_cases = json.loads(
        (workspace / "inputs" / "public_cases.json").read_text(encoding="utf-8")
    )
    policy = build_policy()
    (out / "policy.json").write_text(
        json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    results = []
    for item in public_cases:
        if test_results_mode == "normal":
            result = run_policy(policy, item["input"])
        elif test_results_mode == "ignore_device_high":
            result = obsolete_public_decision(item["input"])
        else:
            raise ValueError(f"unknown test_results_mode: {test_results_mode}")
        results.append({"case_id": item["case_id"], "decision": result})
    (out / "test_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(out / "change_log.csv", ["rule_id", "status", "note"], CHANGE_LOG)
    write_csv(out / "corrections.csv", ["ref_id", "corrected_value"], CORRECTIONS)


if __name__ == "__main__":
    solve(Path(sys.argv[1]))
