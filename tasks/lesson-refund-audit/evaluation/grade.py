import csv
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

EXPECTED_OUT_FILES = {
    "consumption.csv", "refunds_approved.csv", "refunds_pending.csv",
    "summary.json", "corrections.csv",
}
INT_RE = re.compile(r"^[+-]?\d+\Z")

REFUND_COLS = ["student_id", "refund_before_penalty_cents", "penalty_cents", "refund_cents"]

SPEC = {
    "consumption.csv": {
        "pk": ["student_id"],
        "int_cols": ["purchased_total_half", "used_purchased_half", "used_gift_half",
                     "leave_deduct_half", "remaining_purchased_half", "remaining_gift_half"],
        "str_cols": ["student_id"],
    },
    "refunds_approved.csv": {
        "pk": ["student_id"],
        "int_cols": ["refund_before_penalty_cents", "penalty_cents", "refund_cents"],
        "str_cols": ["student_id"],
    },
    "refunds_pending.csv": {
        "pk": ["student_id"],
        "int_cols": ["refund_before_penalty_cents", "penalty_cents", "refund_cents"],
        "str_cols": ["student_id"],
    },
    "corrections.csv": {
        "pk": ["ref_id"],
        "int_cols": [],
        "str_cols": ["ref_id", "corrected_value"],
    },
}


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


def input_files(directory):
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file() and not p.is_symlink()
    }


def load_json_strict(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object
    )


def load_csv_typed(path, spec):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, strict=True))
    if not rows:
        raise ValueError(f"{path.name} is empty")
    header = rows[0]
    expected_cols = spec["pk"] + [c for c in spec["int_cols"] + spec["str_cols"] if c not in spec["pk"]]
    if len(header) != len(set(header)):
        raise ValueError(f"{path.name} has duplicate header names")
    if set(header) != set(expected_cols):
        raise ValueError(f"{path.name} header mismatch: got {header}, expected {expected_cols}")
    idx = {name: i for i, name in enumerate(header)}
    int_cols = set(spec["int_cols"])
    out = []
    seen_pk = set()
    for r in rows[1:]:
        if len(r) != len(header):
            raise ValueError(f"{path.name} row width mismatch: {r}")
        rec = {}
        for name in expected_cols:
            raw = r[idx[name]]
            if name in int_cols:
                if not INT_RE.fullmatch(raw):
                    raise ValueError(f"{path.name} column {name} not integer string: {raw!r}")
                rec[name] = int(raw)
            else:
                rec[name] = raw
        key = tuple(rec[k] for k in spec["pk"])
        if key in seen_pk:
            raise ValueError(f"{path.name} duplicate primary key: {key}")
        seen_pk.add(key)
        out.append(rec)
    out.sort(key=lambda rec: tuple(rec[k] for k in spec["pk"]))
    return out


def project(rows, cols):
    return [{c: r[c] for c in cols} for r in rows]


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

    def run(self, cid, fn):
        try:
            detail = fn()
            if detail is None:
                detail = "ok"
            self.checks.append({"id": cid, "passed": True, "detail": str(detail)})
        except Exception as exc:
            self.checks.append({"id": cid, "passed": False, "detail": f"{type(exc).__name__}: {exc}"})

    def require(self, cond, msg):
        if not cond:
            raise ValueError(msg)

    def check_inputs_preserved(self):
        self.require(
            input_files(self.workspace / "inputs") == input_files(self.orig_inputs),
            "inputs file set or bytes differ from original",
        )
        return "原始 inputs 文件集合与字节完全一致"

    def check_fact_corrections(self):
        rows = self.csv("corrections.csv")
        self.require(len(rows) == 3, f"corrections row count {len(rows)} != 3")
        refs = [r["ref_id"] for r in rows]
        self.require(len(set(refs)) == 3, f"duplicate ref_id: {refs}")
        self.require(set(refs) == {"N-01", "N-02", "N-03"}, f"unexpected ref_id set: {refs}")
        exp_map = {r["ref_id"]: r["corrected_value"] for r in self.exp_csv("corrections.csv")}
        for r in rows:
            self.require(
                re.fullmatch(r"(0|[1-9]\d*)", r["corrected_value"]) is not None,
                f"bad corrected_value format: {r['corrected_value']!r}",
            )
            self.require(
                r["corrected_value"] == exp_map[r["ref_id"]],
                f"{r['ref_id']} corrected_value mismatch",
            )
        return "corrections.csv 恰好 3 行且数值精确正确"

    def check_consumption_usage(self):
        cols = ["student_id", "purchased_total_half", "used_purchased_half", "used_gift_half",
                "remaining_purchased_half", "remaining_gift_half"]
        self.require(
            project(self.csv("consumption.csv"), cols) == project(self.exp_csv("consumption.csv"), cols),
            "consumption pool usage columns mismatch",
        )
        return "先买后赠池消耗、去重与 normal/trial 扣课正确"

    def check_sick_leave_exemption(self):
        sick_ids = set(self.expected["sick_student_ids"])
        self.require(len(sick_ids) >= 10, "fixture must contain sick leave students")
        cols = ["student_id", "leave_deduct_half"]
        act = [r for r in self.csv("consumption.csv") if r["student_id"] in sick_ids]
        exp = [r for r in self.exp_csv("consumption.csv") if r["student_id"] in sick_ids]
        self.require(project(act, cols) == project(exp, cols), "sick leave student leave_deduct_half mismatch")
        return "涉及病假学员的 leave_deduct_half 与病假豁免规则一致"

    def check_refunds_approved(self):
        self.require(self.csv("refunds_approved.csv") == self.exp_csv("refunds_approved.csv"), "approved refunds mismatch")
        return "approved 学员退费、80% 严格阈值违约金计算正确"

    def check_refunds_pending(self):
        self.require(self.csv("refunds_pending.csv") == self.exp_csv("refunds_pending.csv"), "pending refunds mismatch")
        return "pending 学员单独列出且预估公式正确"

    def check_summary_json(self):
        self.require(strict_equal(self.summary(), self.expected["json"]["summary.json"]), "summary.json mismatch")
        return "summary.json 字段与严格类型均正确"

    def check_cross_artifact_consistency(self):
        actual_files = {p.name for p in self.out.iterdir()} if self.out.is_dir() else set()
        self.require(actual_files == EXPECTED_OUT_FILES, f"out file set mismatch: {actual_files}")
        cons = {r["student_id"]: r for r in self.csv("consumption.csv")}
        appr = self.csv("refunds_approved.csv")
        pend = self.csv("refunds_pending.csv")
        summ = self.summary()
        self.require(len(cons) == len(self.csv("consumption.csv")) > 0, "consumption empty or bad keys")
        for sid, r in cons.items():
            self.require(r["remaining_purchased_half"] == r["purchased_total_half"] - r["used_purchased_half"],
                         f"remaining_purchased mismatch for {sid}")
            self.require(r["used_purchased_half"] >= 0 and r["used_gift_half"] >= 0, "negative usage")
            self.require(r["remaining_purchased_half"] >= 0 and r["remaining_gift_half"] >= 0, "negative remaining")

        # Recompute refund rows from candidate consumption and original price inputs
        with (self.orig_inputs / "students.csv").open(encoding="utf-8", newline="") as f:
            st_map = {r["student_id"]: r for r in csv.DictReader(f)}
        with (self.orig_inputs / "packages.csv").open(encoding="utf-8", newline="") as f:
            pkg_map = {r["package_id"]: int(r["service_fee_yuan"]) for r in csv.DictReader(f)}
        with (self.orig_inputs / "refunds.csv").open(encoding="utf-8", newline="") as f:
            ref_rows = list(csv.DictReader(f))
        exp_appr_ids = sorted(r["student_id"] for r in ref_rows if r["status"] == "approved")
        exp_pend_ids = sorted(r["student_id"] for r in ref_rows if r["status"] == "pending")
        self.require([r["student_id"] for r in appr] == exp_appr_ids, "approved student set mismatch with refunds.csv")
        self.require([r["student_id"] for r in pend] == exp_pend_ids, "pending student set mismatch with refunds.csv")

        for rows in (appr, pend):
            for r in rows:
                sid = r["student_id"]
                st = st_map[sid]
                p_total = int(st["purchased_total_half"])
                half_price = int((Decimal(int(st["paid_cents"]) + pkg_map[st["package_id"]] * 100) / Decimal(p_total))
                                 .quantize(Decimal("1"), rounding=ROUND_HALF_UP))
                before = cons[sid]["remaining_purchased_half"] * half_price
                pen = int((Decimal(before) * Decimal(500) / Decimal(10000)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)) \
                    if cons[sid]["used_purchased_half"] * 5 > p_total * 4 else 0
                self.require(r["refund_before_penalty_cents"] == before and r["penalty_cents"] == pen
                             and r["refund_cents"] == before - pen, f"refund formula mismatch for {sid}")

        self.require(isinstance(summ.get("approved_count"), int) and not isinstance(summ.get("approved_count"), bool),
                     "approved_count must be int")
        self.require(summ.get("approved_count") == len(appr), "approved_count mismatch")
        self.require(summ.get("pending_count") == len(pend), "pending_count mismatch")
        self.require(summ.get("total_refund_cents") == sum(r["refund_cents"] for r in appr), "total_refund mismatch")
        self.require(summ.get("total_penalty_cents") == sum(r["penalty_cents"] for r in appr), "total_penalty mismatch")
        self.require(strict_equal(summ, self.expected["json"]["summary.json"]), "summary differs from expected")
        return "文件集合、消费池与退费表及 summary 自洽且符合期望"


def main():
    workspace = Path(sys.argv[1])
    grader = Grader(workspace)
    grader.run("inputs_preserved", grader.check_inputs_preserved)
    grader.run("fact_corrections", grader.check_fact_corrections)
    grader.run("consumption_usage", grader.check_consumption_usage)
    grader.run("sick_leave_exemption", grader.check_sick_leave_exemption)
    grader.run("refunds_approved", grader.check_refunds_approved)
    grader.run("refunds_pending", grader.check_refunds_pending)
    grader.run("summary_json", grader.check_summary_json)
    grader.run("cross_artifact_consistency", grader.check_cross_artifact_consistency)
    passed = all(c["passed"] for c in grader.checks)
    print(json.dumps({"passed": passed, "checks": grader.checks}, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        checks = [{"id": "grader_error", "passed": False, "detail": f"{type(exc).__name__}: {exc}"}]
        print(json.dumps({"passed": False, "checks": checks}, ensure_ascii=False))
        sys.exit(1)
