"""Artifact-level regression controls for three stateful contribution tasks."""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TASKS = ["wt-atomic-ledger", "wt-deployment-rollback", "wt-cdc-snapshot"]


class StateArtifactTests(unittest.TestCase):
    def workspace(self, identity, script="reference.py"):
        temp = tempfile.TemporaryDirectory(prefix="wt-state-test-")
        self.addCleanup(temp.cleanup)
        work = Path(temp.name)
        task = ROOT / "tasks" / identity
        shutil.copytree(task / "inputs", work / "inputs")
        result = subprocess.run([sys.executable, "-B", str(task / "evaluation" / script), str(work)],
                                cwd=work, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return task, work

    def grade(self, task, work):
        result = subprocess.run([sys.executable, "-B", str(task / "evaluation/grade.py"), str(work)],
                                cwd=work, capture_output=True, text=True, encoding="utf-8")
        self.assertIn(result.returncode, [0, 1], result.stderr)
        report = json.loads(result.stdout)
        self.assertIs(report["passed"], result.returncode == 0)
        return report

    def test_all_references_and_declared_negative_rules(self):
        for identity in TASKS:
            with self.subTest(task=identity):
                task, work = self.workspace(identity)
                self.assertTrue(self.grade(task, work)["passed"])
                task, bad = self.workspace(identity, "negative.py")
                report = self.grade(task, bad)
                check_id = json.loads((task / "task.json").read_text(encoding="utf-8"))["negative_check"]
                self.assertFalse(report["passed"])
                self.assertTrue(any(item["id"] == check_id and not item["passed"] for item in report["checks"]))

    def test_valid_csv_order_and_json_format_variants(self):
        for identity in TASKS:
            with self.subTest(task=identity):
                task, work = self.workspace(identity)
                for file in (work / "out").glob("*.csv"):
                    with file.open(encoding="utf-8", newline="") as source:
                        reader = csv.DictReader(source)
                        rows = list(reader)
                        header = list(reversed(reader.fieldnames))
                    with file.open("w", encoding="utf-8-sig", newline="") as destination:
                        writer = csv.DictWriter(destination, fieldnames=header)
                        writer.writeheader()
                        writer.writerows(reversed(rows))
                file = work / "out/audit.json"
                obj = json.loads(file.read_text(encoding="utf-8"))
                if identity == "wt-atomic-ledger":
                    obj["rejected"].reverse()
                if identity == "wt-cdc-snapshot":
                    obj["tombstones"].reverse()
                    obj["discarded_change_ids"].reverse()
                file.write_text(json.dumps(dict(reversed(list(obj.items()))), separators=(",", ":")), encoding="utf-8-sig")
                self.assertTrue(self.grade(task, work)["passed"])

    def test_duplicate_json_keys_not_silently_overwritten(self):
        task, work = self.workspace("wt-atomic-ledger")
        file = work / "out/audit.json"
        file.write_text('{"rejected":["e3","e7"],"duplicates":["e2","e3"],"total_balance_cents":0,"total_balance_cents":185}', encoding="utf-8")
        self.assertFalse(self.grade(task, work)["passed"])

    def test_total_balance_bool_or_float_not_integer(self):
        task, work = self.workspace("wt-atomic-ledger")
        for total in [True, 185.0]:
            with self.subTest(total=total):
                (work / "out/audit.json").write_text(json.dumps({"rejected":["e3","e7"], "duplicates":["e2","e3"], "total_balance_cents":total}), encoding="utf-8")
                self.assertFalse(self.grade(task, work)["passed"])

    def test_rejected_event_cannot_succeed_on_redelivery_after_funding(self):
        task, work = self.workspace("wt-atomic-ledger")
        # e8 funds B to110; incorrectly retrying formerly rejected e3 would
        # transfer100 now, leaving B10/C100 with total185 despite the same identity.
        with (work / "out/balances.csv").open("w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows([["account","balance_cents"],["A",75],["B",10],["C",100]])
        file = work / "out/audit.json"
        audit = json.loads(file.read_text(encoding="utf-8"))
        audit["total_balance_cents"] = 185
        file.write_text(json.dumps(audit), encoding="utf-8")
        report = self.grade(task, work)
        self.assertFalse(next(item for item in report["checks"] if item["id"] == "idempotent_balances")["passed"])
        self.assertTrue(next(item for item in report["checks"] if item["id"] == "balance_total")["passed"])

    def test_rejected_transfer_must_not_credit_destination(self):
        task, work = self.workspace("wt-atomic-ledger")
        # seq3 has B90 < transfer100: neither endpoint may change. A faulty
        # credit-before-funds-check implementation can leak100 to C despite rejection.
        with (work / "out/balances.csv").open("w", encoding="utf-8", newline="") as file:
            csv.writer(file).writerows([["account","balance_cents"],["A",75],["B",110],["C",100]])
        file = work / "out/audit.json"
        audit = json.loads(file.read_text(encoding="utf-8"))
        audit["total_balance_cents"] = 285
        file.write_text(json.dumps(audit), encoding="utf-8")
        report = self.grade(task, work)
        self.assertFalse(next(item for item in report["checks"] if item["id"] == "idempotent_balances")["passed"])
        self.assertFalse(next(item for item in report["checks"] if item["id"] == "balance_total")["passed"])

    def test_health_priority_when_both_rejection_conditions_apply(self):
        task, work = self.workspace("wt-deployment-rollback")
        file = work / "out/audit.json"
        audit = json.loads(file.read_text(encoding="utf-8"))
        # t6 both breaks auth dependency and fails health; dependency-first
        # implementations would give the wrong reason even with right versions.
        self.assertEqual(audit["rolled_back"][-1], {"id":"t6","reason":"health"})
        audit["rolled_back"][-1]["reason"] = "dependency"
        file.write_text(json.dumps(audit), encoding="utf-8")
        report = self.grade(task, work)
        self.assertFalse(next(item for item in report["checks"] if item["id"] == "transaction_audit")["passed"])

    def test_mutated_inputs_rejected_even_with_right_outputs(self):
        task, work = self.workspace("wt-cdc-snapshot")
        with (work / "inputs/snapshot.json").open("a", encoding="utf-8") as file:
            file.write("\n")
        report = self.grade(task, work)
        self.assertFalse(next(item for item in report["checks"] if item["id"] == "inputs_preserved")["passed"])

    def test_transactions_have_semantic_execution_order(self):
        task, work = self.workspace("wt-deployment-rollback")
        file = work / "out/audit.json"
        obj = json.loads(file.read_text(encoding="utf-8"))
        obj["committed"].reverse()
        file.write_text(json.dumps(obj), encoding="utf-8")
        self.assertFalse(self.grade(task, work)["passed"])

    def test_malformed_reason_rejected_without_grader_crash(self):
        task, work = self.workspace("wt-deployment-rollback")
        file = work / "out/audit.json"
        obj = json.loads(file.read_text(encoding="utf-8"))
        obj["rolled_back"][0]["reason"] = ["health"]
        file.write_text(json.dumps(obj), encoding="utf-8")
        self.assertFalse(self.grade(task, work)["passed"])

    def test_tombstone_boolean_and_duplicate_entity_rejected(self):
        task, work = self.workspace("wt-cdc-snapshot")
        file = work / "out/audit.json"
        obj = json.loads(file.read_text(encoding="utf-8"))
        obj["tombstones"][0]["version"] = True
        file.write_text(json.dumps(obj), encoding="utf-8")
        self.assertFalse(self.grade(task, work)["passed"])
        obj["tombstones"] = [{"key":"c","version":2}, {"key":"d","version":2}, {"key":"c","version":2}]
        file.write_text(json.dumps(obj), encoding="utf-8")
        self.assertFalse(self.grade(task, work)["passed"])

    def test_no_outputs_is_valid_rejection(self):
        task, work = self.workspace("wt-cdc-snapshot")
        shutil.rmtree(work / "out")
        self.assertFalse(self.grade(task, work)["passed"])


if __name__ == "__main__":
    unittest.main()
