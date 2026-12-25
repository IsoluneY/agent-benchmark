import csv
import json
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


EXPECTED_OUT_FILES = {"bridge.csv", "group_bridge.csv", "rejected_events.csv", "summary.json", "corrections.csv"}
INT_RE = re.compile(r"^[+-]?\d+$")
SPEC = {
    "bridge.csv": {"pk": ["category"], "int_cols": ["amount_cents"], "str_cols": ["category"]},
    "group_bridge.csv": {
        "pk": ["group_id"],
        "int_cols": ["opening_mrr_cents", "new_cents", "winback_cents", "expansion_cents", "contraction_cents", "churn_cents", "adjustment_cents", "closing_mrr_cents"],
        "str_cols": ["group_id"],
    },
    "rejected_events.csv": {"pk": ["event_id"], "int_cols": [], "str_cols": ["event_id", "reason"]},
    "corrections.csv": {"pk": ["ref_id"], "int_cols": [], "str_cols": ["ref_id", "corrected_value"]},
}
SUMMARY_KEYS = {"group_count", "opening_mrr_cents", "closing_mrr_cents", "net_change_cents", "rejected_count"}
REASONS = {"unknown_target", "invalid_target_type", "out_of_period_target", "amount_exceeds_remaining"}
CATEGORIES = {"opening", "new", "winback", "expansion", "contraction", "churn", "adjustment", "closing"}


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
    for k, v in pairs:
        if k in result:
            raise ValueError(f"duplicate JSON key: {k}")
        result[k] = v
    return result


def input_files(directory):
    if not directory.is_dir():
        raise ValueError("inputs directory missing")
    result = {}
    for p in directory.rglob("*"):
        if p.is_symlink():
            raise ValueError(f"symlink not allowed in inputs: {p}")
        if p.is_file():
            result[p.relative_to(directory).as_posix()] = p.read_bytes()
    return result


def load_json_strict(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)


def load_csv_typed(path, spec):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, strict=True))
    if not rows:
        raise ValueError(f"{path.name} is empty")
    header = rows[0]
    expected_cols = spec["pk"] + [c for c in spec["int_cols"] + spec["str_cols"] if c not in spec["pk"]]
    if len(header) != len(set(header)) or set(header) != set(expected_cols) or len(header) != len(expected_cols):
        raise ValueError(f"{path.name} header mismatch: {header}")
    index = {name: i for i, name in enumerate(header)}
    result = []
    seen = set()
    for raw in rows[1:]:
        if len(raw) != len(header):
            raise ValueError(f"{path.name} row width mismatch")
        rec = {}
        for name in expected_cols:
            value = raw[index[name]]
            if name in spec["int_cols"]:
                if not INT_RE.fullmatch(value):
                    raise ValueError(f"{path.name}.{name} is not an integer string: {value!r}")
                rec[name] = int(value)
            else:
                rec[name] = value
        key = tuple(rec[k] for k in spec["pk"])
        if key in seen:
            raise ValueError(f"{path.name} duplicate primary key: {key}")
        seen.add(key)
        result.append(rec)
    result.sort(key=lambda r: tuple(r[k] for k in spec["pk"]))
    return result


def project(rows, cols):
    return [{c: r[c] for c in cols} for r in rows]


def parse_utc(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def read_input_csv(inputs, name):
    with (inputs / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def independent_replay(inputs):
    """A separate event-state implementation for grading; reference.py is never imported."""
    raw = read_input_csv(inputs, "events.csv")
    by_id = {}
    for event in raw:
        if event["event_id"] in by_id:
            raise ValueError("input event_id duplicate")
        by_id[event["event_id"]] = event

    # Select one delivery per dedup key using a full ordering pass over pre-checkpoint rows.
    eligible = [e for e in raw if e["ts_utc"] < "2026-12-01T00:00:00Z"]
    ordered = sorted(eligible, key=lambda e: (e["dedup_key"], e["ts_utc"], e["event_id"]))
    keep = {}
    for event in ordered:
        keep.setdefault(event["dedup_key"], event)
    replay_events = sorted(
        (e for e in keep.values() if "2026-11-01T00:00:00Z" <= e["ts_utc"] < "2026-12-01T00:00:00Z"),
        key=lambda e: (e["ts_utc"], e["event_id"]),
    )

    opening = {r["group_id"]: int(r["opening_mrr_cents"]) for r in read_input_csv(inputs, "opening.csv")}
    mappings = read_input_csv(inputs, "entity_map.csv")
    rates = {r["currency"]: Decimal(r["avg_rate"]) for r in read_input_csv(inputs, "rates.csv")}
    state = {g: {"opening": value, "new_total": 0, "churn_total": 0, "winback": 0, "expansion": 0, "contraction": 0, "adjustment": 0} for g, value in opening.items()}

    def bucket(group):
        if group not in state:
            state[group] = {"opening": 0, "new_total": 0, "churn_total": 0, "winback": 0, "expansion": 0, "contraction": 0, "adjustment": 0}
        return state[group]

    def group_for(entity):
        choices = [m for m in mappings if m["source_group_id"] == entity and m["effective_month"] <= "2026-11"]
        return max(choices, key=lambda m: (m["effective_month"], m["merged_group_id"]))["merged_group_id"] if choices else entity

    def rhu(value):
        return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    def convert(event):
        rate_bp = int(rates[event["currency"]] * Decimal(10000))
        gross = rhu(Decimal(int(event["amount_cents"])) * Decimal(10000) / Decimal(rate_bp))
        return rhu(Decimal(gross) * Decimal(9400) / Decimal(10000))

    ordinary = {"new", "trial_to_paid", "upgrade", "downgrade", "cancel", "reactivate"}
    live = {}
    rejected = []
    for event in replay_events:
        kind = event["event_type"]
        if kind == "reversal":
            target = by_id.get(event["target_event_id"])
            failure = None
            if target is None:
                failure = "unknown_target"
            elif target["event_type"] not in ordinary:
                failure = "invalid_target_type"
            elif target["event_id"] not in live:
                failure = "out_of_period_target"
            else:
                target_state = live[target["event_id"]]
                if event["reversal_kind"] == "partial":
                    amount = convert(event)
                    if amount <= 0 or amount > target_state["remaining"]:
                        failure = "amount_exceeds_remaining"
                elif event["reversal_kind"] == "full":
                    amount = target_state["remaining"]
                else:
                    raise ValueError("unknown reversal kind")
            if failure:
                rejected.append({"event_id": event["event_id"], "reason": failure})
                continue
            target_state = live[target["event_id"]]
            state[target_state["group"]][target_state["category"]] -= amount
            target_state["remaining"] -= amount
            continue

        group = group_for(event["entity_id"])
        target_bucket = bucket(group)
        amount = convert(event)
        if kind == "compensation":
            target_bucket["adjustment"] += amount
            continue
        if kind == "reactivate":
            category = "winback"
        elif kind == "trial_to_paid":
            seconds = int((parse_utc(event["ts_utc"]) - parse_utc(event["trial_start_utc"])).total_seconds())
            category = "winback" if seconds > 3888000 else "new_total"
        elif kind == "new":
            category = "new_total"
        elif kind == "upgrade":
            category = "expansion"
        elif kind == "downgrade":
            category = "contraction"
        elif kind == "cancel":
            category = "churn_total"
        else:
            raise ValueError(f"unknown event type: {kind}")
        target_bucket[category] += amount
        live[event["event_id"]] = {"group": group, "category": category, "remaining": amount}

    groups = []
    for group in sorted(state):
        b = state[group]
        offset = min(b["new_total"], b["churn_total"]) if b["new_total"] > 0 and b["churn_total"] > 0 else 0
        new_value = b["new_total"] - offset
        churn_value = b["churn_total"] - offset
        closing = b["opening"] + new_value + b["winback"] + b["expansion"] + b["adjustment"] - b["contraction"] - churn_value
        groups.append({
            "group_id": group, "opening_mrr_cents": b["opening"], "new_cents": new_value,
            "winback_cents": b["winback"], "expansion_cents": b["expansion"], "contraction_cents": b["contraction"],
            "churn_cents": churn_value, "adjustment_cents": b["adjustment"], "closing_mrr_cents": closing,
        })
    column_for = {
        "opening": "opening_mrr_cents", "new": "new_cents", "winback": "winback_cents", "expansion": "expansion_cents",
        "contraction": "contraction_cents", "churn": "churn_cents", "adjustment": "adjustment_cents", "closing": "closing_mrr_cents",
    }
    bridge = sorted(({"category": cat, "amount_cents": sum(g[col] for g in groups)} for cat, col in column_for.items()), key=lambda r: r["category"])
    opening_sum = sum(g["opening_mrr_cents"] for g in groups)
    closing_sum = sum(g["closing_mrr_cents"] for g in groups)
    summary = {
        "group_count": len(groups), "opening_mrr_cents": opening_sum, "closing_mrr_cents": closing_sum,
        "net_change_cents": closing_sum - opening_sum, "rejected_count": len(rejected),
    }
    rejected.sort(key=lambda r: r["event_id"])
    return {"csv": {"bridge.csv": bridge, "group_bridge.csv": groups, "rejected_events.csv": rejected}, "json": {"summary.json": summary}}


class Grader:
    def __init__(self, workspace):
        self.workspace = Path(workspace)
        self.task_dir = Path(__file__).resolve().parents[1]
        self.orig_inputs = self.task_dir / "inputs"
        self.expected = load_json_strict(Path(__file__).resolve().parent / "expected.json")
        self.out = self.workspace / "out"
        self._cache = {}
        self.checks = []

    def csv(self, name):
        if name not in self._cache:
            self._cache[name] = load_csv_typed(self.out / name, SPEC[name])
        return self._cache[name]

    def exp_csv(self, name):
        return self.expected["csv"][name]

    def summary(self):
        if "summary" not in self._cache:
            self._cache["summary"] = load_json_strict(self.out / "summary.json")
        return self._cache["summary"]

    def correct(self):
        if "correct" not in self._cache:
            calc = independent_replay(self.orig_inputs)
            for name in ("bridge.csv", "group_bridge.csv", "rejected_events.csv"):
                if not strict_equal(calc["csv"][name], self.exp_csv(name)):
                    raise ValueError(f"expected.json differs from independent replay: {name}")
            if not strict_equal(calc["json"]["summary.json"], self.expected["json"]["summary.json"]):
                raise ValueError("expected summary differs from independent replay")
            self._cache["correct"] = calc
        return self._cache["correct"]

    def run(self, cid, fn):
        try:
            detail = fn()
            self.checks.append({"id": cid, "passed": True, "detail": str(detail or "ok")})
        except Exception as exc:
            self.checks.append({"id": cid, "passed": False, "detail": f"{type(exc).__name__}: {exc}"})

    def require(self, condition, message):
        if not condition:
            raise ValueError(message)

    def check_inputs_preserved(self):
        self.require(input_files(self.workspace / "inputs") == input_files(self.orig_inputs), "inputs file set or bytes differ")
        return "原始 inputs 文件集合与字节完全一致"

    def check_fact_corrections(self):
        rows = self.csv("corrections.csv")
        self.require(len(rows) == 3, "corrections row count != 3")
        refs = [r["ref_id"] for r in rows]
        self.require(len(set(refs)) == 3 and set(refs) == {"N-01", "N-02", "N-03"}, "ref_id set/uniqueness mismatch")
        exp = {r["ref_id"]: r["corrected_value"] for r in self.exp_csv("corrections.csv")}
        for row in rows:
            self.require(re.fullmatch(r"0|[1-9]\d*", row["corrected_value"]) is not None, "bad corrected_value format")
            self.require(row["corrected_value"] == exp[row["ref_id"]], "corrected_value mismatch")
        return "三处客观事实纠正值精确正确"

    def check_replay_dedup_order(self):
        self.correct()
        cols = ["group_id", "new_cents", "winback_cents", "expansion_cents", "contraction_cents", "adjustment_cents"]
        self.require(project(self.csv("group_bridge.csv"), cols) == project(self.exp_csv("group_bridge.csv"), cols), "dedup/order/classification/adjustment columns mismatch")
        return "幂等去重、处理顺序、分类与带符号 adjustment 正确"

    def check_reversal_effects(self):
        self.correct()
        self.require(self.csv("bridge.csv") == self.exp_csv("bridge.csv"), "bridge.csv differs from replay with reversal netting")
        return "八类桥接金额包含 full/partial 撤回冲减且勾稽正确"

    def check_rejected_events(self):
        self.correct()
        rows = self.csv("rejected_events.csv")
        for row in rows:
            self.require(row["reason"] in REASONS, f"invalid rejection reason: {row['reason']}")
        self.require(rows == self.exp_csv("rejected_events.csv"), "rejected event IDs/reasons mismatch")
        return "无效撤回按处理顺序和原因优先级精确登记"

    def check_group_offsets_closing(self):
        self.correct()
        cols = ["group_id", "opening_mrr_cents", "churn_cents", "closing_mrr_cents"]
        self.require(project(self.csv("group_bridge.csv"), cols) == project(self.exp_csv("group_bridge.csv"), cols), "group opening/churn/closing mismatch")
        return "集团期初、撤回后对冲与 closing 正确"

    def check_summary_json(self):
        self.correct()
        summary = self.summary()
        self.require(isinstance(summary, dict) and set(summary) == SUMMARY_KEYS, "summary key set mismatch")
        for key in SUMMARY_KEYS:
            self.require(type(summary[key]) is int, f"summary.{key} must be JSON int")
        self.require(strict_equal(summary, self.expected["json"]["summary.json"]), "summary values mismatch")
        return "summary 五键、严格整数类型与数值正确"

    def check_cross_artifact_consistency(self):
        self.correct()
        self.require(self.out.is_dir(), "out directory missing")
        actual = set()
        for path in self.out.rglob("*"):
            self.require(not path.is_symlink() and path.is_file(), f"non-regular out entry: {path}")
            actual.add(path.relative_to(self.out).as_posix())
        self.require(actual == EXPECTED_OUT_FILES, f"out file set mismatch: {actual}")
        groups = self.csv("group_bridge.csv")
        bridge = self.csv("bridge.csv")
        rejected = self.csv("rejected_events.csv")
        summary = self.summary()
        self.require(len(bridge) == 8 and {r["category"] for r in bridge} == CATEGORIES, "bridge category set mismatch")
        amounts = {r["category"]: r["amount_cents"] for r in bridge}
        for category, column in [("opening", "opening_mrr_cents"), ("new", "new_cents"), ("winback", "winback_cents"), ("expansion", "expansion_cents"), ("contraction", "contraction_cents"), ("churn", "churn_cents"), ("adjustment", "adjustment_cents"), ("closing", "closing_mrr_cents")]:
            self.require(amounts[category] == sum(r[column] for r in groups), f"bridge {category} != sum(groups)")
        for row in groups:
            closing = row["opening_mrr_cents"] + row["new_cents"] + row["winback_cents"] + row["expansion_cents"] + row["adjustment_cents"] - row["contraction_cents"] - row["churn_cents"]
            self.require(row["closing_mrr_cents"] == closing, f"closing identity fails for {row['group_id']}")
        self.require(isinstance(summary, dict) and set(summary) == SUMMARY_KEYS, "summary schema mismatch")
        for key in SUMMARY_KEYS:
            self.require(type(summary[key]) is int, f"summary.{key} strict type mismatch")
        self.require(summary["group_count"] == len(groups), "summary group_count mismatch")
        self.require(summary["opening_mrr_cents"] == amounts["opening"], "summary opening mismatch")
        self.require(summary["closing_mrr_cents"] == amounts["closing"], "summary closing mismatch")
        self.require(summary["net_change_cents"] == amounts["closing"] - amounts["opening"], "summary net change mismatch")
        self.require(summary["rejected_count"] == len(rejected), "summary rejected_count mismatch")
        self.require(strict_equal(groups, self.exp_csv("group_bridge.csv")), "group table differs from expected")
        self.require(strict_equal(bridge, self.exp_csv("bridge.csv")), "bridge differs from expected")
        self.require(strict_equal(rejected, self.exp_csv("rejected_events.csv")), "rejected table differs from expected")
        self.require(strict_equal(summary, self.expected["json"]["summary.json"]), "summary differs from expected")
        return "恰好 5 个文件，schema、桥接勾稽、rejected 与 summary 跨产物一致"


def main():
    grader = Grader(Path(sys.argv[1]))
    grader.run("inputs_preserved", grader.check_inputs_preserved)
    grader.run("replay_dedup_order", grader.check_replay_dedup_order)
    grader.run("reversal_effects", grader.check_reversal_effects)
    grader.run("rejected_events", grader.check_rejected_events)
    grader.run("group_offsets_closing", grader.check_group_offsets_closing)
    grader.run("summary_json", grader.check_summary_json)
    grader.run("fact_corrections", grader.check_fact_corrections)
    grader.run("cross_artifact_consistency", grader.check_cross_artifact_consistency)
    passed = all(c["passed"] for c in grader.checks)
    print(json.dumps({"passed": passed, "checks": grader.checks}, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(json.dumps({"passed": False, "checks": [{"id": "grader_error", "passed": False, "detail": f"{type(exc).__name__}: {exc}"}]}, ensure_ascii=False))
        sys.exit(1)
