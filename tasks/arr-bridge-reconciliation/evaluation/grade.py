import csv
import json
import re
import sys
from pathlib import Path

EXPECTED_OUT_FILES = {"bridge.csv", "group_bridge.csv", "summary.json", "corrections.csv"}
INT_RE = re.compile(r"^[+-]?\d+\Z")

SPEC = {
    "bridge.csv": {
        "pk": ["category"],
        "int_cols": ["amount_cents"],
        "str_cols": ["category"],
    },
    "group_bridge.csv": {
        "pk": ["group_id"],
        "int_cols": ["opening_mrr_cents", "new_cents", "winback_cents", "expansion_cents",
                     "contraction_cents", "churn_cents", "closing_mrr_cents"],
        "str_cols": ["group_id"],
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

    def check_category_bridge(self):
        self.require(self.csv("bridge.csv") == self.exp_csv("bridge.csv"), "bridge.csv mismatch")
        return "bridge.csv 七类金额汇总正确"

    def check_group_classification(self):
        cols = ["group_id", "new_cents", "winback_cents", "expansion_cents"]
        self.require(
            project(self.csv("group_bridge.csv"), cols) == project(self.exp_csv("group_bridge.csv"), cols),
            "group new/winback/expansion mismatch",
        )
        return "集团维度 new/winback/expansion 分类与折算扣税正确"

    def check_group_offsets_closing(self):
        cols = ["group_id", "opening_mrr_cents", "contraction_cents", "churn_cents", "closing_mrr_cents"]
        self.require(
            project(self.csv("group_bridge.csv"), cols) == project(self.exp_csv("group_bridge.csv"), cols),
            "group opening/contraction/churn/closing mismatch",
        )
        return "集团期初、互抵后 churn 与期末 MRR 正确"

    def check_summary_json(self):
        self.require(strict_equal(self.summary(), self.expected["json"]["summary.json"]), "summary.json mismatch")
        return "summary.json 字段与严格类型均正确"

    def check_cross_artifact_consistency(self):
        actual_files = {p.name for p in self.out.iterdir()} if self.out.is_dir() else set()
        self.require(actual_files == EXPECTED_OUT_FILES, f"out file set mismatch: {actual_files}")
        gb = self.csv("group_bridge.csv")
        br = self.csv("bridge.csv")
        summ = self.summary()
        self.require(len(gb) > 0, "empty group_bridge")
        self.require(
            {r["category"] for r in br} == {"opening", "new", "winback", "expansion", "contraction", "churn", "closing"} and len(br) == 7,
            "bridge categories mismatch",
        )
        br_map = {r["category"]: r["amount_cents"] for r in br}
        self.require(br_map["opening"] == sum(r["opening_mrr_cents"] for r in gb), "bridge opening != sum groups")
        self.require(br_map["new"] == sum(r["new_cents"] for r in gb), "bridge new != sum groups")
        self.require(br_map["winback"] == sum(r["winback_cents"] for r in gb), "bridge winback != sum groups")
        self.require(br_map["expansion"] == sum(r["expansion_cents"] for r in gb), "bridge expansion != sum groups")
        self.require(br_map["contraction"] == sum(r["contraction_cents"] for r in gb), "bridge contraction != sum groups")
        self.require(br_map["churn"] == sum(r["churn_cents"] for r in gb), "bridge churn != sum groups")
        self.require(br_map["closing"] == sum(r["closing_mrr_cents"] for r in gb), "bridge closing != sum groups")
        for r in gb:
            expect_close = (r["opening_mrr_cents"] + r["new_cents"] + r["winback_cents"]
                            + r["expansion_cents"] - r["contraction_cents"] - r["churn_cents"])
            self.require(r["closing_mrr_cents"] == expect_close, f"closing identity fails for {r['group_id']}")
        self.require(isinstance(summ.get("group_count"), int) and not isinstance(summ.get("group_count"), bool), "group_count must be int")
        self.require(summ.get("group_count") == len(gb), "summary group_count mismatch")
        self.require(summ.get("closing_mrr_cents") == br_map["closing"], "summary closing mismatch")
        self.require(summ.get("net_change_cents") == br_map["closing"] - br_map["opening"], "summary net_change mismatch")
        self.require(strict_equal(summ, self.expected["json"]["summary.json"]), "summary differs from expected")
        return "文件集合、集团桥接与类别桥接及 JSON 自洽且符合期望"


def main():
    workspace = Path(sys.argv[1])
    grader = Grader(workspace)
    grader.run("inputs_preserved", grader.check_inputs_preserved)
    grader.run("fact_corrections", grader.check_fact_corrections)
    grader.run("category_bridge", grader.check_category_bridge)
    grader.run("group_classification", grader.check_group_classification)
    grader.run("group_offsets_closing", grader.check_group_offsets_closing)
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
