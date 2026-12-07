"""Acceptance regressions for the three planning contribution tasks."""
import csv
from contextlib import contextmanager
import importlib.util
import itertools
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
IDS = ['wt-licensed-dispatch', 'wt-time-window-route', 'wt-pump-schedule']


def load_grader(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_') + '_grade', ROOT / 'tasks' / name / 'evaluation/grade.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@contextmanager
def workspace(name, script='reference.py'):
    task = ROOT / 'tasks' / name
    with tempfile.TemporaryDirectory(prefix='wt-planning-test-') as directory:
        work = Path(directory)
        shutil.copytree(task / 'inputs', work / 'inputs')
        subprocess.run([sys.executable, '-B', str(task / 'evaluation' / script), str(work)], cwd=work, check=True, capture_output=True)
        yield work, load_grader(name)


def verdict(grader, work):
    return all(row['passed'] for row in grader.grade(work))


def replace_json(file, update):
    obj = json.loads(file.read_text(encoding='utf-8'))
    update(obj)
    file.write_text(json.dumps(obj), encoding='utf-8')


class PlanningAcceptanceTests(unittest.TestCase):
    def test_reference_passes_and_critical_negatives_rejected(self):
        for name in IDS:
            with self.subTest(task=name), workspace(name) as (work, grader):
                self.assertTrue(verdict(grader, work))
            with self.subTest(task=name + '-negative'), workspace(name, 'negative.py') as (work, grader):
                checks = {row['id']: row['passed'] for row in grader.grade(work)}
                critical = json.loads((ROOT / 'tasks' / name / 'task.json').read_text(encoding='utf-8'))['negative_check']
                self.assertFalse(checks[critical])

    def test_dispatch_reordered_rows_and_columns_are_equivalent(self):
        with workspace(IDS[0]) as (work, grader):
            with (work / 'out/dispatch.csv').open('w', encoding='utf-8-sig', newline='') as handle:
                csv.writer(handle).writerows([['worker', 'job'], ['D', 'J3'], ['C', 'J2'], ['A', 'J1']])
            self.assertTrue(verdict(grader, work))

    def test_dispatch_rejects_missing_job_even_with_correct_total(self):
        with workspace(IDS[0]) as (work, grader):
            (work / 'out/dispatch.csv').write_text('job,worker\nJ1,A\nJ2,C\nJ2,D\n', encoding='utf-8')
            self.assertFalse(verdict(grader, work))

    def test_route_all_70_feasible_waiting_vectors_are_accepted(self):
        with workspace(IDS[1]) as (work, grader):
            file = work / 'out/route.json'
            answer = json.loads(file.read_text(encoding='utf-8'))
            count = 0
            for a, b, c, d in itertools.product(range(3,9), range(2,13), range(6,15), range(8,19)):
                # For fixed route H-A-B-C-D-H, the four travel+service increments are 3,4,3,5.
                if a >= 3 and b >= a+3 and c >= b+4 and d >= c+3 and d+5 <= 22:
                    answer.update(service_starts=[a,b,c,d], return_time=d+5)
                    file.write_text(json.dumps(answer), encoding='utf-8')
                    self.assertTrue(verdict(grader, work), [a,b,c,d])
                    count += 1
            self.assertEqual(count, 70)

    def test_route_rejects_false_times_types_and_distance(self):
        cases = [dict(service_starts=[2,6,10,13]), dict(return_time=19), dict(return_time=True),
                 dict(distance=13.0), dict(distance=12), dict(service_starts=[3,6,10]),
                 dict(service_starts=[8,11,15,18], return_time=23)]
        for change in cases:
            with self.subTest(change=change), workspace(IDS[1]) as (work, grader):
                replace_json(work / 'out/route.json', lambda obj: obj.update(change))
                self.assertFalse(verdict(grader, work))

    def test_pump_reordered_csv_is_equivalent(self):
        with workspace(IDS[2]) as (work, grader):
            file = work / 'out/schedule.csv'
            with file.open(encoding='utf-8', newline='') as handle:
                rows = list(csv.DictReader(handle))
            with file.open('w', encoding='utf-8', newline='') as handle:
                writer = csv.DictWriter(handle, ['end_level', 'slot', 'pump'])
                writer.writeheader()
                writer.writerows(reversed(rows))
            self.assertTrue(verdict(grader, work))

    def test_pump_rejects_peak_capacity_and_false_reported_level(self):
        with workspace(IDS[2]) as (work, grader):
            file = work / 'out/schedule.csv'
            # Pumping 5 in the first two slots overfills the tank at slot 2.
            file.write_text('slot,pump,end_level\n1,5,6\n2,5,7\n3,0,4\n4,3,5\n5,3,4\n6,3,6\n', encoding='utf-8')
            checks = {row['id']: row['passed'] for row in grader.grade(work)}
            self.assertFalse(checks['water_constraints'])
        with workspace(IDS[2]) as (work, grader):
            file = work / 'out/schedule.csv'
            file.write_text(file.read_text(encoding='utf-8').replace('1,3,4', '1,3,5'), encoding='utf-8')
            self.assertFalse(verdict(grader, work))

    def test_all_reject_input_mutation(self):
        for name in IDS:
            with self.subTest(task=name), workspace(name) as (work, grader):
                file = work / 'inputs/policy.json'
                file.write_text(file.read_text(encoding='utf-8') + '\n', encoding='utf-8')
                checks = {row['id']: row['passed'] for row in grader.grade(work)}
                self.assertFalse(checks['inputs_preserved'])

    def test_malformed_output_is_a_valid_rejection_not_engineering_failure(self):
        for name in IDS:
            with self.subTest(task=name), workspace(name) as (work, grader):
                file = work / ('out/route.json' if name == IDS[1] else 'out/summary.json')
                for content in ['null', '{"total_cost":NaN}', '{"total_cost":51,"total_cost":51}', '{broken']:
                    file.write_text(content, encoding='utf-8')
                    result = subprocess.run([sys.executable, '-B', str(ROOT / 'tasks' / name / 'evaluation/grade.py'), str(work)], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 1, result.stderr)
                    self.assertFalse(json.loads(result.stdout)['passed'])


if __name__ == '__main__':
    unittest.main()
