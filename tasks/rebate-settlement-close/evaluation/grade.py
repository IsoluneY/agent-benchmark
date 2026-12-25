import csv
import json
import re
import sys
from pathlib import Path

EXPECTED_OUT_FILES = {"settlement.csv", "order_audit.csv", "summary.json", "corrections.csv"}
INT_RE = re.compile(r"^[+-]?\d+\Z")

SPEC = {
    "settlement.csv": {
        "pk": ["dealer_id"],
        "int_cols": ["basis_cents", "rebate_before_cap_cents", "rebate_cents"],
        "str_cols": ["dealer_id", "group_id", "tier", "capped"],
    },
    "order_audit.csv": {
        "pk": ["order_id"],
        "int_cols": ["counted_basis_cents"],
        "str_cols": ["order_id", "included", "exclude_reason"],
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

    def check_order_audit(self):
        self.require(self.csv("order_audit.csv") == self.exp_csv("order_audit.csv"), "order_audit mismatch")
        return "订单纳入判定、排除原因码与计入回款贡献正确"

    def check_settlement_basis(self):
        cols = ["dealer_id", "group_id", "tier", "basis_cents"]
        self.require(
            project(self.csv("settlement.csv"), cols) == project(self.exp_csv("settlement.csv"), cols),
            "settlement group_id/basis_cents mismatch",
        )
        return "集团归属、退货冲减、贴息扣减与 basis_cents 正确"

    def check_settlement_rebate(self):
        cols = ["dealer_id", "rebate_before_cap_cents", "rebate_cents", "capped"]
        self.require(
            project(self.csv("settlement.csv"), cols) == project(self.exp_csv("settlement.csv"), cols),
            "settlement rebate/cap mismatch",
        )
        return "超额累进、第三档费率与分级封顶正确"

    def check_summary_json(self):
        self.require(strict_equal(self.summary(), self.expected["json"]["summary.json"]), "summary.json mismatch")
        return "summary.json 字段与严格类型均正确"

    def check_cross_artifact_consistency(self):
        actual_files = {p.name for p in self.out.iterdir()} if self.out.is_dir() else set()
        self.require(actual_files == EXPECTED_OUT_FILES, f"out file set mismatch: {actual_files}")
        s = self.csv("settlement.csv")
        a = self.csv("order_audit.csv")
        summ = self.summary()
        self.require(len(s) > 0 and len(a) > 0, "empty CSV output")
        # Candidate self-consistency
        self.require(summ.get("dealer_count") == len(s), "dealer_count != len(settlement)")
        self.require(summ.get("total_basis_cents") == sum(r["basis_cents"] for r in s), "total_basis mismatch")
        self.require(summ.get("total_rebate_cents") == sum(r["rebate_cents"] for r in s), "total_rebate mismatch")
        self.require(
            summ.get("capped_dealer_ids") == sorted(r["dealer_id"] for r in s if r["capped"] == "true"),
            "capped_dealer_ids inconsistent with settlement",
        )
        self.require(all(r["capped"] in ("true", "false") for r in s), "capped must be true/false string")
        for r in s:
            self.require(
                (r["rebate_before_cap_cents"] > r["rebate_cents"]) == (r["capped"] == "true"),
                f"capped flag inconsistent for {r['dealer_id']}",
            )
        self.require(
            sum(r["counted_basis_cents"] for r in a if r["included"] == "true") >= 0,
            "negative counted_basis_cents",
        )
        self.require(all(r["exclude_reason"] == "" for r in a if r["included"] == "true"), "included rows must have empty reason")
        self.require(all(r["exclude_reason"] != "" for r in a if r["included"] == "false"), "excluded rows must have non-empty reason")
        # Consistency with expected aggregates
        self.require(strict_equal(self.summary(), self.expected["json"]["summary.json"]), "summary differs from expected")
        return "交付文件集合、表间自洽与期望汇总一致"


def main():
    workspace = Path(sys.argv[1])
    grader = Grader(workspace)
    grader.run("inputs_preserved", grader.check_inputs_preserved)
    grader.run("fact_corrections", grader.check_fact_corrections)
    grader.run("order_audit", grader.check_order_audit)
    grader.run("settlement_basis", grader.check_settlement_basis)
    grader.run("settlement_rebate", grader.check_settlement_rebate)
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
