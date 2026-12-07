"""Offline evidence regressions for personal baseline reporting."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import wutian_summary as reporting


class BaselineReportingTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(prefix='wt-report-test-')))

    def write(self, path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding='utf-8')

    def attempt(self, task_id='wt-fixture', name='run-1', earned=2, status='completed',
                local=True, exported=True, mode='live', config_task=None):
        score = None if earned is None else {
            'earned': earned, 'possible': 2, 'passed': earned == 2,
            'checks': [{'id': str(i), 'passed': i < earned, 'detail': 'fixture'} for i in range(2)],
        }
        result = {'status': status, 'score': score}
        config = {'mode': mode, 'task': {'id': config_task or task_id}}
        record = {'id': task_id, 'run': 'runs/' + name, 'result': deepcopy(result),
                  'baseline_exit_code': 0 if score and score['passed'] else 1,
                  'export_exit_code': 0 if exported else None,
                  'shared_result': f'results/{task_id}/{name}' if exported else None}
        folders = ([self.root / record['run']] if local else [])
        if exported:
            folders.append(self.root / record['shared_result'])
        for folder in folders:
            self.write(folder / 'config.json', config)
            self.write(folder / 'result.json', result)
            if score is not None:
                self.write(folder / 'score.json', score)
        return record

    def summary(self, records, task_ids=('wt-fixture',)):
        return reporting.collect_summary(self.root, {'runs': records}, task_ids)

    def test_local_attempt_is_not_an_exported_completion_or_pass(self):
        result = self.summary([self.attempt(exported=False)])
        counts = result['counts']
        self.assertEqual((counts['attempted'], counts['live_valid'], counts['exported']), (1, 1, 0))
        self.assertEqual((counts['completed'], counts['passed'], counts['earned'], counts['possible']), (0, 0, 0, 0))
        self.assertIn('未导出', result['tasks']['wt-fixture'][0]['issues'])

    def test_portable_export_retains_completed_model_failure(self):
        result = self.summary([self.attempt(earned=1, local=False)])
        counts = result['counts']
        self.assertEqual((counts['live_valid'], counts['exported'], counts['completed'], counts['passed']), (1, 1, 1, 0))
        self.assertEqual((counts['earned'], counts['possible']), (1, 2))
        audit = result['tasks']['wt-fixture'][0]
        self.assertEqual(audit['status'], 'completed')
        self.assertFalse(audit['issues'])
        self.assertIn('../../../results/wt-fixture/run-1', reporting.attempt_text(audit, 1, '../../../'))

    def test_bad_export_metadata_cannot_supply_live_results(self):
        for case in ('mock', 'wrong_task', 'missing_directory', 'score_disagrees', 'manifest_disagrees', 'outside_results'):
            with self.subTest(case=case):
                record = self.attempt(name=case, local=False, mode='mock' if case == 'mock' else 'live',
                                      config_task='other-task' if case == 'wrong_task' else None)
                shared = self.root / record['shared_result']
                if case == 'missing_directory':
                    record['shared_result'] += '-missing'
                elif case == 'score_disagrees':
                    score = json.loads((shared / 'score.json').read_text(encoding='utf-8'))
                    score['checks'][0]['detail'] = 'different saved score'
                    self.write(shared / 'score.json', score)
                elif case == 'manifest_disagrees':
                    record['result']['status'] = 'timeout'
                elif case == 'outside_results':
                    record['shared_result'] = '../outside'
                result = self.summary([record])
                self.assertEqual((result['counts']['attempted'], result['counts']['live_valid'],
                                  result['counts']['exported'], result['counts']['passed']), (1, 0, 0, 0))
                self.assertTrue(result['tasks']['wt-fixture'][0]['issues'])

    def test_export_must_agree_with_present_local_evidence(self):
        record = self.attempt()
        shared = self.root / record['shared_result']
        self.write(shared / 'config.json', {'mode': 'live', 'task': {'id': 'wt-fixture'}, 'changed': True})
        result = self.summary([record])
        self.assertEqual((result['counts']['live_valid'], result['counts']['exported']), (1, 0))
        self.assertIn('共享证据与本地证据不一致', result['tasks']['wt-fixture'][0]['issues'])

    def test_all_attempts_and_scored_infrastructure_failures_are_retained(self):
        records = [self.attempt(name='timeout', status='timeout', earned=1), self.attempt(name='success')]
        result = self.summary(records)
        counts = result['counts']
        self.assertEqual((counts['attempted'], counts['attempted_tasks'], counts['exported']), (2, 1, 2))
        self.assertEqual((counts['completed'], counts['passed'], counts['earned'], counts['possible']), (1, 1, 3, 4))
        self.assertEqual([run['status'] for run in result['tasks']['wt-fixture']], ['timeout', 'completed'])

    def test_ten_local_attempts_do_not_check_off_shared_evidence(self):
        docs = self.root / 'docs/members/wutian'
        task_ids = ['wt-fixture-' + str(i) for i in range(10)]
        records = [self.attempt(task_id=task_id, name='local-' + str(i), exported=False)
                   for i, task_id in enumerate(task_ids)]
        self.write(docs / 'task-selection.json', {'tasks': [{'id': task_id, 'focus': 'fixture'} for task_id in task_ids]})
        self.write(docs / 'verification.json', {
            'all_verified': True, 'tasks': 10,
            'records': [{'id': task_id, 'report': {'reference.py': {'earned': 2, 'possible': 2},
                                                 'negative.py': {'earned': 1, 'possible': 2}}}
                        for task_id in task_ids],
        })
        self.write(docs / 'baseline-runs.json', {'runs': records})
        for task_id in task_ids:
            self.write(self.root / 'tasks' / task_id / 'task.json', {'revision': 1, 'deliverable': 'fixture'})
        (self.root / 'tasks/README.md').write_text('# Tasks\n', encoding='utf-8')
        with patch.object(reporting, 'ROOT', self.root), patch.object(reporting, 'DOCS', docs), redirect_stdout(io.StringIO()):
            reporting.main()
        pr = (docs / 'PR.md').read_text(encoding='utf-8')
        self.assertIn('基线尝试：10/10题、10次', pr)
        self.assertIn('导出且证据一致：0/10题、0次', pr)
        self.assertIn('全项通过：0次', pr)
        self.assertIn('- [ ] 每题真实基线及共享证据', pr)
        self.assertNotIn('- [x] 每题真实尝试及共享证据齐全', pr)


if __name__ == '__main__':
    unittest.main()
