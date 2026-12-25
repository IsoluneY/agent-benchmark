import csv
import json
import re
import sys
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

OUT_FILES = {"consumption.csv", "refunds_approved.csv", "refunds_pending.csv", "summary.json", "corrections.csv", "refund_rules.json"}
INT_RE = re.compile(r"^[+-]?\d+\Z")
SPEC = {
    "consumption.csv": {"pk": ["student_id"], "int_cols": ["purchased_total_half", "used_purchased_half", "used_gift_half", "leave_deduct_half", "remaining_purchased_half", "remaining_gift_half"], "str_cols": ["student_id"]},
    "refunds_approved.csv": {"pk": ["student_id"], "int_cols": ["refund_before_penalty_cents", "penalty_cents", "refund_cents"], "str_cols": ["student_id"]},
    "refunds_pending.csv": {"pk": ["student_id"], "int_cols": ["refund_before_penalty_cents", "penalty_cents", "refund_cents"], "str_cols": ["student_id"]},
    "corrections.csv": {"pk": ["ref_id"], "int_cols": [], "str_cols": ["ref_id", "corrected_value"]},
}
TABLES = ("consumption.csv", "refunds_approved.csv", "refunds_pending.csv")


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


def load_typed(path, spec):
    with path.open(encoding="utf-8-sig", newline="") as f:
        matrix = list(csv.reader(f, strict=True))
    if not matrix:
        raise ValueError(f"empty {path.name}")
    columns = spec["pk"] + [c for c in spec["int_cols"] + spec["str_cols"] if c not in spec["pk"]]
    header = matrix[0]
    if len(header) != len(set(header)) or set(header) != set(columns):
        raise ValueError(f"bad header for {path.name}")
    pos = {c: i for i, c in enumerate(header)}
    result, seen = [], set()
    for raw in matrix[1:]:
        if len(raw) != len(header):
            raise ValueError("CSV row width mismatch")
        row = {}
        for col in columns:
            if col in spec["int_cols"]:
                if not INT_RE.fullmatch(raw[pos[col]]):
                    raise ValueError(f"invalid integer {raw[pos[col]]!r}")
                row[col] = int(raw[pos[col]])
            else:
                row[col] = raw[pos[col]]
        key = tuple(row[k] for k in spec["pk"])
        if key in seen:
            raise ValueError(f"duplicate key {key}")
        seen.add(key)
        result.append(row)
    return sorted(result, key=lambda r: tuple(r[k] for k in spec["pk"]))


def raw_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def file_map(path):
    return {p.relative_to(path).as_posix(): p.read_bytes() for p in path.rglob("*") if p.is_file() and not p.is_symlink()}


def keys(obj, fields, name):
    if type(obj) is not dict or set(obj) != set(fields):
        raise ValueError(f"{name} must have exactly {sorted(fields)}")


def integer(value, name, positive=False):
    if type(value) is not int or value < (1 if positive else 0):
        raise ValueError(f"{name} must be a {'positive' if positive else 'non-negative'} integer")


def validate_rules(rules):
    keys(rules, ["dedup", "normal_deduct_half", "leave", "consumption_order", "consumption_sequence", "service_fee_yuan_to_cents", "penalty", "refund_status_split", "rounding"], "rules")
    keys(rules["dedup"], ["signed_preference", "time_priority", "tiebreak"], "dedup")
    if rules["dedup"] != {"signed_preference": "teacher_signed_first", "time_priority": "earliest", "tiebreak": "checkin_id_min"}:
        raise ValueError("unsupported dedup enum")
    integer(rules["normal_deduct_half"], "normal_deduct_half")
    keys(rules["leave"], ["advance_threshold_min", "temporary_deduct_half", "sick_requires_proof"], "leave")
    integer(rules["leave"]["advance_threshold_min"], "advance_threshold_min")
    integer(rules["leave"]["temporary_deduct_half"], "temporary_deduct_half")
    if type(rules["leave"]["sick_requires_proof"]) is not bool:
        raise ValueError("sick_requires_proof must be boolean")
    if rules["consumption_order"] not in ("purchased_then_gift", "gift_then_purchased") or type(rules["consumption_order"]) is not str:
        raise ValueError("unsupported consumption_order")
    if rules["consumption_sequence"] != "checkin_time_then_id" or type(rules["consumption_sequence"]) is not str:
        raise ValueError("unsupported consumption_sequence")
    integer(rules["service_fee_yuan_to_cents"], "service_fee_yuan_to_cents", positive=True)
    keys(rules["penalty"], ["threshold_numerator", "threshold_denominator", "strict", "penalty_bp"], "penalty")
    integer(rules["penalty"]["threshold_numerator"], "threshold numerator", positive=True)
    integer(rules["penalty"]["threshold_denominator"], "threshold denominator", positive=True)
    if type(rules["penalty"]["strict"]) is not bool:
        raise ValueError("penalty.strict must be boolean")
    integer(rules["penalty"]["penalty_bp"], "penalty_bp")
    if rules["refund_status_split"] != ["approved", "pending"] or type(rules["refund_status_split"]) is not list:
        raise ValueError("refund_status_split must be [approved,pending]")
    if rules["rounding"] != "half_up" or type(rules["rounding"]) is not str:
        raise ValueError("unsupported rounding")
    return rules


def evaluate(rules, inputs):
    """Independent grader implementation; no reference import."""
    students = raw_csv(inputs / "students.csv")
    fees = {p["package_id"]: int(p["service_fee_yuan"]) for p in raw_csv(inputs / "packages.csv")}
    requests = raw_csv(inputs / "refunds.csv")
    grouped = {}
    for event in raw_csv(inputs / "checkins.csv"):
        grouped.setdefault((event["student_id"], event["lesson_id"]), []).append(event)
    selected = {}
    for (sid, _lesson), events in grouped.items():
        signed = [e for e in events if e["teacher_signed"] == "true"]
        candidates = signed or events
        chosen = min(candidates, key=lambda e: (datetime.fromisoformat(e["checkin_time"]), e["checkin_id"]))
        selected.setdefault(sid, []).append(chosen)

    def half_up(number):
        return int(number.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    usage_rows, refund_by_id = [], {}
    for student in sorted(students, key=lambda s: s["student_id"]):
        sid = student["student_id"]
        total_p, total_g = int(student["purchased_total_half"]), int(student["gift_total_half"])
        remain = {"p": total_p, "g": total_g}
        used = {"p": 0, "g": 0}
        leave_total = 0
        timeline = sorted(selected.get(sid, []), key=lambda e: (datetime.fromisoformat(e["checkin_time"]), e["checkin_id"]))
        for event in timeline:
            if event["teacher_signed"] != "true" or event["lesson_type"] == "trial":
                amount = 0
            elif event["lesson_type"] == "normal":
                amount = rules["normal_deduct_half"]
            else:
                if event["lesson_type"] != "leave":
                    raise ValueError("unknown lesson_type")
                if int(event["leave_advance_min"]) >= rules["leave"]["advance_threshold_min"]:
                    amount = 0
                elif event["leave_type"] == "sick" and rules["leave"]["sick_requires_proof"] and event["proof_no"].strip():
                    amount = 0
                else:
                    amount = rules["leave"]["temporary_deduct_half"]
            sequence = ("p", "g") if rules["consumption_order"] == "purchased_then_gift" else ("g", "p")
            outstanding = amount
            for pool in sequence:
                taken = min(remain[pool], outstanding)
                remain[pool] -= taken
                used[pool] += taken
                outstanding -= taken
            if outstanding:
                raise ValueError("pools exhausted")
            if event["lesson_type"] == "leave" and event["teacher_signed"] == "true":
                leave_total += amount
        usage_rows.append({"student_id": sid, "purchased_total_half": total_p, "used_purchased_half": used["p"], "used_gift_half": used["g"],
                           "leave_deduct_half": leave_total, "remaining_purchased_half": remain["p"], "remaining_gift_half": remain["g"]})
        unit = half_up(Decimal(int(student["paid_cents"]) + fees[student["package_id"]] * rules["service_fee_yuan_to_cents"]) / total_p)
        before = remain["p"] * unit
        p = rules["penalty"]
        left, right = used["p"] * p["threshold_denominator"], total_p * p["threshold_numerator"]
        trigger = left > right if p["strict"] else left >= right
        penalty = half_up(Decimal(before) * p["penalty_bp"] / 10000) if trigger else 0
        refund_by_id[sid] = {"student_id": sid, "refund_before_penalty_cents": before, "penalty_cents": penalty, "refund_cents": before - penalty}
    approved_status, pending_status = rules["refund_status_split"]
    approved = [refund_by_id[r["student_id"]] for r in sorted(requests, key=lambda r: r["student_id"]) if r["status"] == approved_status]
    pending = [refund_by_id[r["student_id"]] for r in sorted(requests, key=lambda r: r["student_id"]) if r["status"] == pending_status]
    summary = {"approved_count": len(approved), "pending_count": len(pending), "total_refund_cents": sum(r["refund_cents"] for r in approved), "total_penalty_cents": sum(r["penalty_cents"] for r in approved)}
    return {"csv": {"consumption.csv": usage_rows, "refunds_approved.csv": approved, "refunds_pending.csv": pending}, "json": {"summary.json": summary}}


class Grader:
    def __init__(self, workspace):
        self.workspace = Path(workspace)
        self.task = Path(__file__).resolve().parents[1]
        self.out = self.workspace / "out"
        self.expected = load_json(self.task / "evaluation" / "expected.json")
        self.cache, self.checks = {}, []

    def csv(self, name):
        if name not in self.cache:
            self.cache[name] = load_typed(self.out / name, SPEC[name])
        return self.cache[name]

    def summary(self):
        if "summary" not in self.cache:
            self.cache["summary"] = load_json(self.out / "summary.json")
        return self.cache["summary"]

    def rules(self):
        if "rules" not in self.cache:
            self.cache["rules"] = validate_rules(load_json(self.out / "refund_rules.json"))
        return self.cache["rules"]

    def run(self, cid, fn):
        try:
            self.checks.append({"id": cid, "passed": True, "detail": str(fn() or "ok")})
        except Exception as exc:
            self.checks.append({"id": cid, "passed": False, "detail": f"{type(exc).__name__}: {exc}"})

    @staticmethod
    def require(ok, message):
        if not ok:
            raise ValueError(message)

    def inputs_preserved(self):
        self.require(file_map(self.workspace / "inputs") == file_map(self.task / "inputs"), "inputs changed")
        return "原始输入（含 DSL 规范）逐字节保持不变"

    def fact_corrections(self):
        rows = self.csv("corrections.csv")
        self.require(len(rows) == 3 and {r["ref_id"] for r in rows} == {"N-01", "N-02", "N-03"}, "bad correction rows")
        exp = {r["ref_id"]: r["corrected_value"] for r in self.expected["csv"]["corrections.csv"]}
        for row in rows:
            self.require(re.fullmatch(r"0|[1-9]\d*", row["corrected_value"]) is not None, "bad correction format")
            self.require(row["corrected_value"] == exp[row["ref_id"]], "wrong correction")
        return "3 处事实换算纠错正确"

    def consumption_usage(self):
        self.require(self.csv("consumption.csv") == self.expected["csv"]["consumption.csv"], "consumption mismatch")
        return "公开去重、请假、池顺序及全部消课字段正确"

    def refunds_approved(self):
        self.require(self.csv("refunds_approved.csv") == self.expected["csv"]["refunds_approved.csv"], "approved mismatch")
        return "公开 approved 退费与严格 80% 阈值正确"

    def refunds_pending(self):
        self.require(self.csv("refunds_pending.csv") == self.expected["csv"]["refunds_pending.csv"], "pending mismatch")
        return "公开 pending 分流及预估金额正确"

    def cross_artifact(self):
        files = {p.name for p in self.out.iterdir()} if self.out.is_dir() else set()
        self.require(files == OUT_FILES, f"out files mismatch: {files}")
        usage, approved, pending, summary = self.csv("consumption.csv"), self.csv("refunds_approved.csv"), self.csv("refunds_pending.csv"), self.summary()
        by_id = {r["student_id"]: r for r in usage}
        for sid, row in by_id.items():
            self.require(row["remaining_purchased_half"] == row["purchased_total_half"] - row["used_purchased_half"], f"bad purchase total for {sid}")
            self.require(min(row["remaining_purchased_half"], row["remaining_gift_half"], row["used_purchased_half"], row["used_gift_half"]) >= 0, "negative usage")
        self.require(summary.get("approved_count") == len(approved) and summary.get("pending_count") == len(pending), "summary counts inconsistent")
        self.require(summary.get("total_refund_cents") == sum(r["refund_cents"] for r in approved), "refund total inconsistent")
        self.require(summary.get("total_penalty_cents") == sum(r["penalty_cents"] for r in approved), "penalty total inconsistent")
        for row in approved + pending:
            sid = row["student_id"]
            self.require(row["refund_cents"] == row["refund_before_penalty_cents"] - row["penalty_cents"], f"refund arithmetic mismatch for {sid}")
            self.require(sid in by_id, "refund student missing from consumption")
        self.require(strict_equal(summary, self.expected["json"]["summary.json"]), "summary differs from expected")
        return "6 个交付文件、严格 JSON 类型与跨表金额自洽"

    def rules_schema(self):
        self.rules()
        return "DSL 固定键、枚举、整数和布尔类型合法"

    def rules_public_consistency(self):
        candidate = {"csv": {name: self.csv(name) for name in TABLES}, "json": {"summary.json": self.summary()}}
        self.require(strict_equal(evaluate(self.rules(), self.task / "inputs"), candidate), "public DSL recomputation differs")
        return "DSL 公开输入重算与全部公开产物完全一致"

    def rules_hidden_variants(self):
        fixtures = sorted(p for p in (self.task / "evaluation" / "fixtures").iterdir() if p.is_dir())
        self.require(len(fixtures) >= 3, "fewer than 3 fixtures")
        for fixture in fixtures:
            self.require(strict_equal(evaluate(self.rules(), fixture), load_json(fixture / "expected.json")), f"hidden {fixture.name} mismatch")
        return f"{len(fixtures)} 组新学员/边界隐藏变体全部通过"


def main(workspace):
    g = Grader(workspace)
    for cid, fn in [("inputs_preserved", g.inputs_preserved), ("fact_corrections", g.fact_corrections),
                    ("consumption_usage", g.consumption_usage), ("refunds_approved", g.refunds_approved),
                    ("refunds_pending", g.refunds_pending), ("cross_artifact_consistency", g.cross_artifact),
                    ("rules_schema", g.rules_schema), ("rules_public_consistency", g.rules_public_consistency),
                    ("rules_hidden_variants", g.rules_hidden_variants)]:
        g.run(cid, fn)
    return g.checks


if __name__ == "__main__":
    try:
        checks = main(Path(sys.argv[1]))
    except Exception as exc:
        checks = [{"id": "grader_error", "passed": False, "detail": f"{type(exc).__name__}: {exc}"}]
    passed = all(c["passed"] for c in checks)
    print(json.dumps({"passed": passed, "checks": checks}, ensure_ascii=False))
    sys.exit(0 if passed else 1)
