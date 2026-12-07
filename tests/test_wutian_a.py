"""Acceptance boundaries for the four operations tasks; never call a live model."""
import csv
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TASK_IDS = ["wt-expense-policy", "wt-sla-credit", "wt-dependency-upgrade", "wt-redaction-plan"]


def module_for(task_id):
    file = ROOT / "tasks" / task_id / "evaluation/grade.py"
    spec = importlib.util.spec_from_file_location(task_id.replace("-", "_"), file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class OperationsAcceptanceTests(unittest.TestCase):
    def workspace(self, task_id, script="reference.py"):
        temporary = tempfile.TemporaryDirectory(prefix="wt-acceptance-")
        self.addCleanup(temporary.cleanup)
        workspace = Path(temporary.name)
        task = ROOT / "tasks" / task_id
        shutil.copytree(task / "inputs", workspace / "inputs")
        subprocess.run([sys.executable, "-B", str(task / "evaluation" / script), str(workspace)],
                       cwd=workspace, capture_output=True, check=True, timeout=10)
        return workspace

    def verdict(self, task_id, workspace):
        return {row["id"]: row["passed"] for row in module_for(task_id).grade(workspace)}

    def test_references_pass_and_documented_critical_negatives_fail(self):
        for task_id in TASK_IDS:
            with self.subTest(task=task_id):
                expected = self.workspace(task_id)
                self.assertTrue(all(self.verdict(task_id, expected).values()))
                negative = self.workspace(task_id, "negative.py")
                critical = json.loads((ROOT / "tasks" / task_id / "task.json").read_text(encoding="utf-8"))["negative_check"]
                result = self.verdict(task_id, negative)
                self.assertFalse(result[critical])
                self.assertTrue(result["inputs_preserved"])

    def test_csv_reordering_quotes_and_bom_are_equivalent(self):
        task_id = "wt-expense-policy"
        workspace = self.workspace(task_id)
        file = workspace / "out/reimbursement.csv"
        with file.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        with file.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["claim", "pay_cents", "status"], quoting=csv.QUOTE_ALL)
            writer.writeheader()
            writer.writerows(reversed(rows))
        self.assertTrue(all(self.verdict(task_id, workspace).values()))

    def test_duplicate_csv_claim_is_rejected(self):
        task_id = "wt-expense-policy"
        workspace = self.workspace(task_id)
        file = workspace / "out/reimbursement.csv"
        with file.open("a", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerow(["C01", 1200, "paid"])
        self.assertFalse(self.verdict(task_id, workspace)["claim_coverage"])

    def test_csv_zero_padded_integers_are_equivalent_but_signs_and_floats_fail(self):
        task_id = "wt-expense-policy"
        workspace = self.workspace(task_id)
        file = workspace / "out/reimbursement.csv"
        with file.open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        for row in rows:
            row["pay_cents"] = row["pay_cents"].zfill(6)
        def write_rows():
            with file.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=["claim","pay_cents","status"])
                writer.writeheader()
                writer.writerows(rows)
        write_rows()
        self.assertTrue(all(self.verdict(task_id, workspace).values()))
        for invalid in ["-1200", "+1200", "1200.0"]:
            with self.subTest(value=invalid):
                rows[0]["pay_cents"] = invalid
                write_rows()
                self.assertFalse(self.verdict(task_id, workspace)["claim_coverage"])

    def test_sla_wholly_maintenance_incident_must_be_excluded(self):
        task_id = "wt-sla-credit"
        workspace = self.workspace(task_id)
        outages = json.loads((workspace / "inputs/outages.json").read_text(encoding="utf-8"))
        hidden = next(row for row in outages if row["id"] == "O6")
        self.assertEqual((hidden["service"], hidden["severity"], hidden["start"], hidden["end"]),
                         ("api", "major", 19, 22))
        file = workspace / "out/sla-audit.json"
        obj = json.loads(file.read_text(encoding="utf-8"))
        self.assertNotIn("O6", obj["counted_incidents"])
        self.assertEqual((obj["downtime_minutes"], obj["credit_cents"]), (40,600))
        obj["counted_incidents"].append("O6")
        file.write_text(json.dumps(obj), encoding="utf-8")
        result = self.verdict(task_id, workspace)
        self.assertTrue(result["covered_minutes"])
        self.assertTrue(result["credit"])
        self.assertFalse(result["incident_scope"])

    def test_non_integer_json_summary_cannot_masquerade_as_amount(self):
        task_id = "wt-expense-policy"
        for invalid in [16715.0, True, "16715"]:
            with self.subTest(value=invalid):
                workspace = self.workspace(task_id)
                file = workspace / "out/summary.json"
                obj = json.loads(file.read_text(encoding="utf-8"))
                obj["total_cents"] = invalid
                file.write_text(json.dumps(obj), encoding="utf-8")
                self.assertFalse(self.verdict(task_id, workspace)["summary"])

    def test_expense_revision2_exercises_declared_edge_rules(self):
        task_id = "wt-expense-policy"
        workspace = self.workspace(task_id)
        with (workspace / "out/reimbursement.csv").open(encoding="utf-8", newline="") as file:
            rows = {r["claim"]: r for r in csv.DictReader(file)}
        self.assertEqual(len(rows), 11)
        self.assertEqual((rows["C08"]["status"], rows["C08"]["pay_cents"]), ("unapproved", "0"))
        self.assertEqual((rows["C09"]["status"], rows["C09"]["pay_cents"]), ("duplicate", "0"))
        self.assertEqual((rows["C10"]["status"], rows["C10"]["pay_cents"]), ("paid", "0"))
        # Two EUR minor units at 7.25 CNY cents yield 14.50 cents, so half-up is 15.
        self.assertEqual((rows["C11"]["status"], rows["C11"]["pay_cents"]), ("paid", "15"))
        summary = json.loads((workspace / "out/summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary, {"total_cents":16715, "counts":{"paid":6,"duplicate":2,"unapproved":2,"excluded":1}})

    def test_expense_revision2_rejects_plausible_boundary_mistakes(self):
        task_id = "wt-expense-policy"
        mistakes = [("C11", "pay_cents", "14", "daily_limits"),
                    ("C09", "pay_cents", "600", "daily_limits"),
                    ("C10", "status", "excluded", "eligibility")]
        for claim, field, value, critical in mistakes:
            with self.subTest(claim=claim, field=field):
                workspace = self.workspace(task_id)
                file = workspace / "out/reimbursement.csv"
                with file.open(encoding="utf-8", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                next(row for row in rows if row["claim"] == claim)[field] = value
                with file.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=["claim","pay_cents","status"])
                    writer.writeheader()
                    writer.writerows(rows)
                # Keep aggregate arithmetic internally consistent: correctness still needs the rule.
                summary = {"total_cents":sum(int(r["pay_cents"]) for r in rows),
                           "counts":{s:sum(r["status"] == s for r in rows)
                                     for s in ["paid","duplicate","unapproved","excluded"]}}
                (workspace / "out/summary.json").write_text(json.dumps(summary), encoding="utf-8")
                result = self.verdict(task_id, workspace)
                self.assertTrue(result["claim_coverage"])
                self.assertFalse(result[critical])

    def test_json_object_and_semantic_array_order_are_equivalent(self):
        filenames = {"wt-sla-credit": "sla-audit.json", "wt-dependency-upgrade": "upgrade-plan.json",
                     "wt-redaction-plan": "redaction-plan.json"}
        for task_id, filename in filenames.items():
            with self.subTest(task=task_id):
                workspace = self.workspace(task_id)
                file = workspace / "out" / filename
                obj = json.loads(file.read_text(encoding="utf-8"))
                if task_id == "wt-sla-credit":
                    obj["counted_incidents"].reverse()
                elif task_id == "wt-dependency-upgrade":
                    obj["upgrades"].reverse()
                    for row in obj["upgrades"]: row["advisories"].reverse()
                else:
                    obj["documents"].reverse()
                    for row in obj["documents"]: row["redact_fields"].reverse()
                obj = dict(reversed(list(obj.items())))
                file.write_text(json.dumps(obj, indent=4) + "\n", encoding="utf-8-sig")
                self.assertTrue(all(self.verdict(task_id, workspace).values()))

    def test_duplicate_json_keys_and_nan_are_valid_rejections(self):
        task_id = "wt-sla-credit"
        for content in ['{"downtime_minutes":40,"downtime_minutes":41,"credit_cents":600,"counted_incidents":["O1","O2","O4"]}',
                        '{"downtime_minutes":NaN,"credit_cents":600,"counted_incidents":["O1","O2","O4"]}',
                        '{"downtime_minutes":true,"credit_cents":600,"counted_incidents":["O1","O2","O4"]}']:
            with self.subTest(content=content):
                workspace = self.workspace(task_id)
                (workspace / "out/sla-audit.json").write_text(content, encoding="utf-8")
                self.assertFalse(self.verdict(task_id, workspace)["covered_minutes"])

    def test_duplicate_ids_missing_output_and_changed_input_rejected(self):
        task_id = "wt-redaction-plan"
        workspace = self.workspace(task_id)
        file = workspace / "out/redaction-plan.json"
        obj = json.loads(file.read_text(encoding="utf-8"))
        obj["documents"][0]["redact_fields"].append("f2")
        file.write_text(json.dumps(obj), encoding="utf-8")
        self.assertFalse(self.verdict(task_id, workspace)["document_coverage"])
        file.unlink()
        self.assertFalse(self.verdict(task_id, workspace)["document_coverage"])
        (workspace / "inputs/extra.json").write_text("{}", encoding="utf-8")
        self.assertFalse(self.verdict(task_id, workspace)["inputs_preserved"])

    def test_overredaction_and_extra_upgrade_are_rejected(self):
        task_id = "wt-redaction-plan"
        workspace = self.workspace(task_id)
        file = workspace / "out/redaction-plan.json"
        obj = json.loads(file.read_text(encoding="utf-8"))
        obj["documents"][0]["redact_fields"].append("f1")
        file.write_text(json.dumps(obj), encoding="utf-8")
        self.assertFalse(self.verdict(task_id, workspace)["minimal_redaction"])
        task_id = "wt-dependency-upgrade"
        workspace = self.workspace(task_id)
        file = workspace / "out/upgrade-plan.json"
        obj = json.loads(file.read_text(encoding="utf-8"))
        obj["upgrades"].append({"package":"tool", "from":"0.9.0", "to":"1.0.0", "advisories":[]})
        file.write_text(json.dumps(obj), encoding="utf-8")
        self.assertFalse(self.verdict(task_id, workspace)["production_scope"])


if __name__ == "__main__": unittest.main()
