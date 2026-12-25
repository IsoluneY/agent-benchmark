import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmark.results import export_run


class ResultExportTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="hw3-export-test-")))
        self.enterContext(patch("benchmark.results.ROOT", self.root))
        self.run = self.root / "runs" / "fixture-run"
        self.run.mkdir(parents=True)
        (self.run / "config.json").write_text(json.dumps({"task": {"id": "fixture"}, "mode": "live"}))
        (self.run / "result.json").write_text(json.dumps({"status": "request_limit"}))
        (self.run / "score.json").write_text(json.dumps({"passed": False}))
        (self.run / "workspace/out").mkdir(parents=True)
        (self.run / "workspace/out/table.csv").write_bytes(b"id,value\r\n1,2\r\n")
        self.original = json.dumps({"path": str(Path.home() / "temporary")}) + "\n"
        (self.run / "trace.jsonl").write_text(self.original, encoding="utf-8")

    def test_preserves_artifact_bytes_and_failure_status(self):
        self.assertEqual(export_run(self.run), 0)
        target = self.root / "results/fixture/fixture-run"
        self.assertEqual((target / "workspace/out/table.csv").read_bytes(), b"id,value\r\n1,2\r\n")
        self.assertEqual(json.loads((target / "result.json").read_text())["status"], "request_limit")
        trace = gzip.decompress((target / "trace.jsonl.gz").read_bytes()).decode()
        self.assertIn("<USER_HOME>", trace)
        self.assertNotIn(json.dumps(str(Path.home()))[1:-1], trace)
        self.assertEqual((self.run / "trace.jsonl").read_text(encoding="utf-8"), self.original)
        with self.assertRaises(ValueError):
            export_run(self.run)

    def test_skips_bytecode_without_changing_raw_run_or_skipping_sources(self):
        cache = self.run / "workspace/__pycache__/plan.cpython-312.pyc"
        cache.parent.mkdir()
        cache.write_bytes(str(Path.home()).encode())
        source = self.run / "workspace/plan.py"
        source.write_bytes(b"print(123)\r\n")
        marker = json.dumps({"path": str(self.root / "node_modules")})
        (self.run / "trace.jsonl").write_text(marker, encoding="utf-8")
        self.assertEqual(export_run(self.run), 0)
        target = self.root / "results/fixture/fixture-run"
        self.assertFalse((target / cache.relative_to(self.run)).exists())
        self.assertEqual(cache.read_bytes(), str(Path.home()).encode())
        self.assertEqual((target / "workspace/plan.py").read_bytes(), source.read_bytes())
        trace = gzip.decompress((target / "trace.jsonl.gz").read_bytes()).decode()
        self.assertIn("<REPO>", trace)
        self.assertNotIn(json.dumps(str(self.root))[1:-1], trace)

    def test_credential_failure_does_not_publish_partial_results(self):
        secret = "sk-" + "x" * 32
        (self.run / "workspace/out/accidental.txt").write_text(secret)
        with self.assertRaises(ValueError) as caught:
            export_run(self.run)
        self.assertNotIn(secret, str(caught.exception))
        self.assertFalse((self.root / "results/fixture/fixture-run").exists())

    def test_personal_path_inside_artifact_requires_review(self):
        (self.run / "workspace/out/path.txt").write_text(str(Path.home()))
        with self.assertRaises(ValueError):
            export_run(self.run)
        self.assertFalse((self.root / "results/fixture/fixture-run").exists())

    def test_refuses_an_unrelated_directory(self):
        with self.assertRaises(ValueError):
            export_run(self.root)
