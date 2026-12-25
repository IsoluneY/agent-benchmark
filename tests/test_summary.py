import json
import tempfile
import unittest
from pathlib import Path

from benchmark.summary import classify, summarize


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.spec = {"id": "proof", "revision": 3}
        self.base = {"timeout_seconds": 300}
        self.config = {"mode": "live", "task": self.spec, "baseline": self.base}

    def group(self, elapsed, passed=True, status="completed", **config):
        result = dict(status=status, elapsed_seconds=elapsed, score={"passed": passed})
        return classify({**self.config, **config}, result, self.spec, self.base)[0]

    def test_wall_time_before_outcome(self):
        for passed in (True, False):
            self.assertEqual(self.group(300, passed), "formal")
            self.assertEqual(self.group(300.001, passed), "over_budget")
            self.assertEqual(self.group(301, passed, "timeout"), "over_budget")
            self.assertEqual(self.group(301, passed, baseline={"timeout_seconds": 600}), "over_budget")

    def test_exclusions(self):
        for bad in (None, -1, True, float("nan"), float("inf"), "300"):
            self.assertEqual(self.group(bad), "excluded")
        self.assertEqual(self.group(120, mode="mock"), "excluded")
        self.assertEqual(self.group(210, status="provider_error"), "excluded")
        self.assertEqual(self.group(90, task=dict(self.spec, revision=2)), "excluded")
        self.assertEqual(self.group(90, baseline={"timeout_seconds": 1000}), "excluded")

    def test_empty_workspace_left_after_checkout_is_not_an_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            (root / "configs/baseline.json").write_text(json.dumps(self.base), encoding="utf-8")
            run = root / "results/proof/old-run"
            (run / "workspace/out").mkdir(parents=True)
            self.assertEqual(summarize(root)["formal_runs"], 0)
            (run / "result.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                summarize(root)

    def test_every_valid_run_counts_and_no_slow_run_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def write(relative, value):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(value), encoding="utf-8")

            write("configs/baseline.json", self.base)
            write("tasks/proof/task.json", self.spec)
            for i, (t, ok) in enumerate([(80, False),(300,True),(305,True),(301,False)]):
                name = f"results/proof/run-{i}"
                write(name+"/config.json", self.config)
                write(name+"/result.json", dict(status="completed", elapsed_seconds=t, score={"passed":ok}))
            stats = summarize(root)
            self.assertEqual(stats["formal_tasks"], 1)
            self.assertEqual(stats["formal_runs"], 2)
            self.assertEqual(stats["passed_runs"], 1)
            self.assertEqual([r["run"] for r in stats["over_budget"]], ["run-2", "run-3"])
            self.assertFalse(stats["excluded"])
            write("tasks/candidates.json", ["proof"])
            staged = summarize(root)
            self.assertEqual((staged["formal_tasks"], staged["formal_runs"], staged["passed_runs"]), (0,0,0))
            self.assertEqual((staged["candidate_tasks"], staged["candidate_runs"]), (1,2))
            self.assertEqual([r["passed"] for r in staged["candidates"]], [False, True])
            self.assertEqual(staged["over_budget"], stats["over_budget"])
            write("tasks/candidates.json", ["proof","proof"])
            with self.assertRaises(ValueError):
                summarize(root)
