import csv
import json
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TASK_IDS = [
    "rebate-settlement-close",
    "arr-bridge-reconciliation",
    "lesson-refund-audit",
    "session-attribution-audit",
    "wave-dispatch-cutoff",
    "overtime-roster-audit",
    "contract-compliance-screen",
    "incident-timeline-reconstruct",
    "release-policy-compose",
    "vendor-award-evaluation",
]


def run_script(task_dir, script, workspace):
    return subprocess.run(
        [sys.executable, "-B", str(task_dir / "evaluation" / script), str(workspace)],
        cwd=workspace, capture_output=True, text=True, timeout=45, check=False,
    )


def run_grade(task_dir, workspace):
    proc = run_script(task_dir, "grade.py", workspace)
    report = json.loads(proc.stdout)
    return proc.returncode, report


class WenboTasksRegressionTest(unittest.TestCase):
    def test_reference_negative_and_format_equivalence(self):
        rng = random.Random(20261225)
        for task_id in TASK_IDS:
            with self.subTest(task=task_id):
                task_dir = ROOT / "tasks" / task_id
                spec = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
                self.assertEqual(spec["id"], task_id)
                self.assertIsInstance(spec["revision"], int)
                self.assertGreaterEqual(spec["revision"], 1)

                with tempfile.TemporaryDirectory(prefix="wb-ref-") as tmp:
                    ws = Path(tmp)
                    shutil.copytree(task_dir / "inputs", ws / "inputs")
                    ref = run_script(task_dir, "reference.py", ws)
                    self.assertEqual(ref.returncode, 0, ref.stderr)
                    rc, report = run_grade(task_dir, ws)
                    self.assertEqual(rc, 0, report)
                    self.assertTrue(report["passed"], report)

                    # Shuffle CSV rows and reformat JSON to verify grader accepts format variants.
                    for csv_path in (ws / "out").glob("*.csv"):
                        with csv_path.open(encoding="utf-8-sig", newline="") as fh:
                            rows = list(csv.reader(fh))
                        header, body = rows[0], rows[1:]
                        rng.shuffle(body)
                        with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                            writer = csv.writer(fh)
                            writer.writerow(header)
                            writer.writerows(body)
                    for json_path in (ws / "out").glob("*.json"):
                        data = json.loads(json_path.read_text(encoding="utf-8-sig"))
                        if isinstance(data, dict):
                            items = list(data.items())
                            rng.shuffle(items)
                            data = dict(items)
                        json_path.write_text("\n\n" + json.dumps(data, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
                    rc_fmt, report_fmt = run_grade(task_dir, ws)
                    self.assertEqual(rc_fmt, 0, report_fmt)
                    self.assertTrue(report_fmt["passed"], report_fmt)

                with tempfile.TemporaryDirectory(prefix="wb-neg-") as tmp:
                    ws = Path(tmp)
                    shutil.copytree(task_dir / "inputs", ws / "inputs")
                    neg = run_script(task_dir, "negative.py", ws)
                    self.assertEqual(neg.returncode, 0, neg.stderr)
                    rc_neg, report_neg = run_grade(task_dir, ws)
                    self.assertEqual(rc_neg, 1, report_neg)
                    self.assertFalse(report_neg["passed"])
                    failed_ids = {c["id"] for c in report_neg["checks"] if not c["passed"]}
                    self.assertIn(spec["negative_check"], failed_ids, report_neg)


if __name__ == "__main__":
    unittest.main()
