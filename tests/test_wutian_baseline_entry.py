"""Entry failures must remain observable without pretending that the model ran."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('wutian_baseline_entry', ROOT / 'tools/wutian_baseline.py')
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)


class EntryFailureTests(unittest.TestCase):
    def test_setup_failure_with_no_config_is_recorded_and_not_exported(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            docs = root / 'docs'
            docs.mkdir()
            (root / 'runs').mkdir()
            (docs / 'task-selection.json').write_text(json.dumps({'tasks':[{'id':'wt-test'}]}), encoding='utf-8')

            def fail_setup(command, **kwargs):
                run = root / 'runs/20261207-wt-test-fault'
                run.mkdir()
                (run / 'result.json').write_text(json.dumps({'status':'setup_error','score':None}), encoding='utf-8')
                return subprocess.CompletedProcess(command,2,'run allocated\n','Pi version mismatch\n')

            with patch.object(entry,'ROOT',root), patch.object(entry,'DOCS',docs), \
                 patch.object(entry,'environment_key',return_value='test-only-placeholder'), \
                 patch.object(entry.subprocess,'run',side_effect=fail_setup) as run, \
                 patch.object(sys,'argv',['wutian_baseline.py']), \
                 contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit): entry.main()
            record = json.loads((docs/'baseline-runs.json').read_text(encoding='utf-8'))['runs'][0]
            self.assertEqual(run.call_count,1)
            self.assertEqual(record['result']['status'],'setup_error')
            self.assertEqual(record['baseline_exit_code'],2)
            self.assertIsNone(record['shared_result'])
            self.assertIsNone(record['export_exit_code'])
            self.assertIn('Pi version mismatch',record['entry_stderr'])


if __name__=='__main__': unittest.main()
