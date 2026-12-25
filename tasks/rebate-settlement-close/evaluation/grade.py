import csv
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

EXPECTED_OUT_FILES = {"settlement.csv", "order_audit.csv", "summary.json", "corrections.csv", "rebate_rules.json"}
INT_RE = re.compile(r"^[+-]?\d+\Z")
SPEC = {
    "settlement.csv": {"pk": ["dealer_id"], "int_cols": ["basis_cents", "rebate_before_cap_cents", "rebate_cents"],
                       "str_cols": ["dealer_id", "group_id", "tier", "capped"]},
    "order_audit.csv": {"pk": ["order_id"], "int_cols": ["counted_basis_cents"],
                        "str_cols": ["order_id", "included", "exclude_reason"]},
    "corrections.csv": {"pk": ["ref_id"], "int_cols": [], "str_cols": ["ref_id", "corrected_value"]},
}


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


def load_csv_typed(path, spec):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, strict=True))
    if not rows:
        raise ValueError(f"{path.name} is empty")
    header = rows[0]
    columns = spec["pk"] + [c for c in spec["int_cols"] + spec["str_cols"] if c not in spec["pk"]]
    if len(header) != len(set(header)) or set(header) != set(columns):
        raise ValueError(f"{path.name} header mismatch")
    index = {name: i for i, name in enumerate(header)}
    result, seen = [], set()
    for raw in rows[1:]:
        if len(raw) != len(header):
            raise ValueError(f"{path.name} row width mismatch")
        rec = {}
        for name in columns:
            value = raw[index[name]]
            if name in spec["int_cols"]:
                if not INT_RE.fullmatch(value):
                    raise ValueError(f"invalid integer {value!r}")
                rec[name] = int(value)
            else:
                rec[name] = value
        key = tuple(rec[k] for k in spec["pk"])
        if key in seen:
            raise ValueError(f"duplicate primary key {key}")
        seen.add(key)
        result.append(rec)
    return sorted(result, key=lambda r: tuple(r[k] for k in spec["pk"]))


def raw_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def file_map(directory):
    return {p.relative_to(directory).as_posix(): p.read_bytes() for p in directory.rglob("*") if p.is_file() and not p.is_symlink()}


def keys(obj, expected, path):
    if type(obj) is not dict or set(obj) != set(expected):
        raise ValueError(f"{path} must be an object with exactly {sorted(expected)}")


def integer(value, path, positive=False):
    if type(value) is not int or value < (1 if positive else 0):
        raise ValueError(f"{path} must be a {'positive' if positive else 'non-negative'} JSON integer")


def validate_rules(rules):
    keys(rules, ["order_filter", "return_haircut_bp", "region_deductions", "tiers", "caps", "group_attribution", "rounding"], "rules")
    filt = rules["order_filter"]
    keys(filt, ["status", "window_start", "window_end", "window_bounds", "timezone_offset_seconds"], "order_filter")
    if type(filt["status"]) is not str or not filt["status"]:
        raise ValueError("order_filter.status must be a non-empty string")
    for field in ("window_start", "window_end"):
        if type(filt[field]) is not str:
            raise ValueError(f"{field} must be a string")
        datetime.fromisoformat(filt[field])
    if filt["window_bounds"] != "start_inclusive_end_exclusive" or type(filt["window_bounds"]) is not str:
        raise ValueError("unsupported window_bounds")
    integer(filt["timezone_offset_seconds"], "timezone_offset_seconds")
    integer(rules["return_haircut_bp"], "return_haircut_bp")
    if type(rules["region_deductions"]) is not list:
        raise ValueError("region_deductions must be a list")
    regions = set()
    for i, item in enumerate(rules["region_deductions"]):
        keys(item, ["region", "bp"], f"region_deductions[{i}]")
        if type(item["region"]) is not str or not item["region"] or item["region"] in regions:
            raise ValueError("region names must be unique non-empty strings")
        regions.add(item["region"])
        integer(item["bp"], "region bp")
    if type(rules["tiers"]) is not list or not rules["tiers"]:
        raise ValueError("tiers must be a non-empty list")
    previous = 0
    for i, item in enumerate(rules["tiers"]):
        keys(item, ["up_to_cents", "rate_bp"], f"tiers[{i}]")
        upper = item["up_to_cents"]
        if upper is None:
            if i != len(rules["tiers"]) - 1:
                raise ValueError("only final tier may be unbounded")
        else:
            integer(upper, "tier upper", positive=True)
            if upper <= previous:
                raise ValueError("tier uppers must strictly increase")
            previous = upper
        integer(item["rate_bp"], "tier rate")
    if type(rules["caps"]) is not list:
        raise ValueError("caps must be a list")
    tiers = set()
    for i, item in enumerate(rules["caps"]):
        keys(item, ["tier", "cap_cents"], f"caps[{i}]")
        if type(item["tier"]) is not str or not item["tier"] or item["tier"] in tiers:
            raise ValueError("cap tiers must be unique non-empty strings")
        tiers.add(item["tier"])
        if item["cap_cents"] is not None:
            integer(item["cap_cents"], "cap_cents")
    if rules["group_attribution"] != "shipped_date" or type(rules["group_attribution"]) is not str:
        raise ValueError("unsupported group_attribution")
    if rules["rounding"] != "half_up" or type(rules["rounding"]) is not str:
        raise ValueError("unsupported rounding")
    return rules


def evaluate(rules, inputs):
    """Independent grader-side interpreter; reference.py is never imported."""
    filt = rules["order_filter"]
    zone = timezone(timedelta(seconds=filt["timezone_offset_seconds"]))
    start, end = datetime.fromisoformat(filt["window_start"]), datetime.fromisoformat(filt["window_end"])
    dealers = raw_csv(inputs / "dealers.csv")
    dealer_map = {d["dealer_id"]: d for d in dealers}
    changes = {}
    for row in raw_csv(inputs / "group_change.csv"):
        changes.setdefault(row["dealer_id"], []).append(row)

    def resolve(did, day):
        eligible = [c for c in changes.get(did, []) if c["effective_date"] <= day]
        return max(eligible, key=lambda c: (c["effective_date"], c["new_group_id"]))["new_group_id"] if eligible else dealer_map[did]["group_id"]

    def rounded(value):
        return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    aggregate = {d["dealer_id"]: [0, 0, set()] for d in dealers}
    audits = []
    for order in raw_csv(inputs / "orders.csv"):
        shipped = datetime.fromisoformat(order["shipped_at"])
        included = order["status"] == filt["status"] and start <= shipped < end
        did = order["dealer_id"]
        if included:
            contribution = int(order["gross_cents"])
            aggregate[did][0] += contribution
            aggregate[did][1] += int(order["refund_cents"])
            aggregate[did][2].add(resolve(did, shipped.astimezone(zone).date().isoformat()))
            reason = ""
        else:
            contribution = 0
            reason = "not_delivered" if order["status"] != filt["status"] else "outside_window"
        audits.append({"order_id": order["order_id"], "included": str(included).lower(), "exclude_reason": reason, "counted_basis_cents": contribution})
    audits.sort(key=lambda r: r["order_id"])
    region_bp = {r["region"]: r["bp"] for r in rules["region_deductions"]}
    cap_by_tier = {r["tier"]: r["cap_cents"] for r in rules["caps"]}
    settlements = []
    fallback = (end.astimezone(zone) - timedelta(days=1)).date().isoformat()
    for dealer in sorted(dealers, key=lambda d: d["dealer_id"]):
        gross, refund, groups = aggregate[dealer["dealer_id"]]
        net = max(0, gross - rounded(Decimal(refund) * rules["return_haircut_bp"] / 10000))
        basis = max(0, net - rounded(Decimal(net) * region_bp.get(dealer["region"], 0) / 10000))
        numerator, lower = 0, 0
        for band in rules["tiers"]:
            upper = band["up_to_cents"]
            segment = max(0, basis - lower) if upper is None else max(0, min(basis, upper) - lower)
            numerator += segment * band["rate_bp"]
            if upper is not None:
                lower = upper
        before = rounded(Decimal(numerator) / 10000)
        cap = cap_by_tier.get(dealer["tier"])
        if len(groups) > 1:
            raise ValueError("inconsistent group attribution")
        settlements.append({"dealer_id": dealer["dealer_id"], "group_id": next(iter(groups)) if groups else resolve(dealer["dealer_id"], fallback),
                            "tier": dealer["tier"], "basis_cents": basis, "rebate_before_cap_cents": before,
                            "rebate_cents": before if cap is None else min(before, cap),
                            "capped": str(cap is not None and before > cap).lower()})
    summary = {"dealer_count": len(settlements), "total_basis_cents": sum(r["basis_cents"] for r in settlements),
               "total_rebate_cents": sum(r["rebate_cents"] for r in settlements),
               "capped_dealer_ids": [r["dealer_id"] for r in settlements if r["capped"] == "true"]}
    return {"csv": {"settlement.csv": settlements, "order_audit.csv": audits}, "json": {"summary.json": summary}}


class Grader:
    def __init__(self, workspace):
        self.workspace = Path(workspace)
        self.task = Path(__file__).resolve().parents[1]
        self.out = self.workspace / "out"
        self.expected = load_json(self.task / "evaluation" / "expected.json")
        self.cache = {}
        self.checks = []

    def csv(self, name):
        if name not in self.cache:
            self.cache[name] = load_csv_typed(self.out / name, SPEC[name])
        return self.cache[name]

    def summary(self):
        if "summary" not in self.cache:
            self.cache["summary"] = load_json(self.out / "summary.json")
        return self.cache["summary"]

    def rules(self):
        if "rules" not in self.cache:
            self.cache["rules"] = validate_rules(load_json(self.out / "rebate_rules.json"))
        return self.cache["rules"]

    def candidate_artifacts(self):
        return {"csv": {name: self.csv(name) for name in ("settlement.csv", "order_audit.csv")},
                "json": {"summary.json": self.summary()}}

    def run(self, cid, fn):
        try:
            detail = fn() or "ok"
            self.checks.append({"id": cid, "passed": True, "detail": str(detail)})
        except Exception as exc:
            self.checks.append({"id": cid, "passed": False, "detail": f"{type(exc).__name__}: {exc}"})

    @staticmethod
    def require(condition, message):
        if not condition:
            raise ValueError(message)

    def inputs_preserved(self):
        self.require(file_map(self.workspace / "inputs") == file_map(self.task / "inputs"), "inputs differ")
        return "原始输入（含 DSL 规范）逐字节保持不变"

    def fact_corrections(self):
        rows = self.csv("corrections.csv")
        self.require(len(rows) == 3 and {r["ref_id"] for r in rows} == {"N-01", "N-02", "N-03"}, "corrections rows/refs mismatch")
        expected = {r["ref_id"]: r["corrected_value"] for r in self.expected["csv"]["corrections.csv"]}
        for row in rows:
            self.require(re.fullmatch(r"0|[1-9]\d*", row["corrected_value"]) is not None, "bad correction format")
            self.require(row["corrected_value"] == expected[row["ref_id"]], "wrong correction")
        return "3 处客观换算纠错精确正确"

    def order_audit(self):
        self.require(self.csv("order_audit.csv") == self.expected["csv"]["order_audit.csv"], "order_audit mismatch")
        return "公开订单过滤、原因码与贡献金额正确"

    def settlement_basis(self):
        cols = ["dealer_id", "group_id", "tier", "basis_cents"]
        project = lambda rows: [{c: r[c] for c in cols} for r in rows]
        self.require(project(self.csv("settlement.csv")) == project(self.expected["csv"]["settlement.csv"]), "basis/group mismatch")
        return "公开集团归属、退货及区域扣减正确"

    def settlement_rebate(self):
        cols = ["dealer_id", "rebate_before_cap_cents", "rebate_cents", "capped"]
        project = lambda rows: [{c: r[c] for c in cols} for r in rows]
        self.require(project(self.csv("settlement.csv")) == project(self.expected["csv"]["settlement.csv"]), "rebate/cap mismatch")
        return "公开超额累进与分级封顶正确"

    def cross_artifact(self):
        actual = {p.name for p in self.out.iterdir()} if self.out.is_dir() else set()
        self.require(actual == EXPECTED_OUT_FILES, f"out file set mismatch: {actual}")
        settlement, audit, summary = self.csv("settlement.csv"), self.csv("order_audit.csv"), self.summary()
        self.require(summary.get("dealer_count") == len(settlement), "dealer_count inconsistent")
        self.require(summary.get("total_basis_cents") == sum(r["basis_cents"] for r in settlement), "basis total inconsistent")
        self.require(summary.get("total_rebate_cents") == sum(r["rebate_cents"] for r in settlement), "rebate total inconsistent")
        self.require(summary.get("capped_dealer_ids") == sorted(r["dealer_id"] for r in settlement if r["capped"] == "true"), "capped IDs inconsistent")
        self.require(all((r["rebate_before_cap_cents"] > r["rebate_cents"]) == (r["capped"] == "true") for r in settlement), "capped flag inconsistent")
        self.require(all((r["exclude_reason"] == "") == (r["included"] == "true") for r in audit), "audit reason/included inconsistent")
        self.require(strict_equal(summary, self.expected["json"]["summary.json"]), "summary differs from expected")
        return "5 个交付文件、跨表汇总与严格 JSON 类型均正确"

    def rules_schema(self):
        self.rules()
        return "DSL 固定键集合、枚举、整数及 null 类型全部合法"

    def rules_public_consistency(self):
        computed = evaluate(self.rules(), self.task / "inputs")
        self.require(strict_equal(computed, self.candidate_artifacts()), "DSL public recomputation differs from delivered artifacts")
        return "DSL 在公开输入上的完整重算与候选 CSV/JSON 完全一致"

    def rules_hidden_variants(self):
        fixtures = sorted(p for p in (self.task / "evaluation" / "fixtures").iterdir() if p.is_dir())
        self.require(len(fixtures) >= 3, "fewer than 3 hidden fixtures")
        for fixture in fixtures:
            actual = evaluate(self.rules(), fixture)
            expected = load_json(fixture / "expected.json")
            self.require(strict_equal(actual, expected), f"hidden variant {fixture.name} mismatch")
        return f"{len(fixtures)} 组隐藏输入变体全部通过独立期望比对"


def main(workspace):
    g = Grader(workspace)
    for cid, fn in [("inputs_preserved", g.inputs_preserved), ("fact_corrections", g.fact_corrections),
                    ("order_audit", g.order_audit), ("settlement_basis", g.settlement_basis),
                    ("settlement_rebate", g.settlement_rebate), ("cross_artifact_consistency", g.cross_artifact),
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
