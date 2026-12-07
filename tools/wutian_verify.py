"""Verify the ten personal tasks through the repository's actual check CLI."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/members/wutian'


def task_ids():
    return [t['id'] for t in json.loads((DOCS / 'task-selection.json').read_text(encoding='utf-8'))['tasks']]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=DOCS / 'verification.json')
    args = parser.parse_args()
    records = []
    for task_id in task_ids():
        task = ROOT / 'tasks' / task_id
        command = [sys.executable, '-X', 'utf8', 'bench.py', 'check', task_id]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=110)
        try:
            report = json.loads(result.stdout)
        except ValueError:
            report = None
        records.append({'id':task_id, 'command':command, 'exit_code':result.returncode,
                        'report':report, 'stderr':result.stderr,
                        'task_files_sha256':{p.relative_to(task).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                                            for p in sorted(task.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}})
        print(task_id + ': ' + ('verified' if result.returncode == 0 and report and report.get('verified') else 'FAILED'))
    success = all(r['exit_code'] == 0 and r['report'] and r['report'].get('verified') is True for r in records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({'created_utc':datetime.now(timezone.utc).isoformat(),
                                     'scope':'reference and critical negative checks; not model evaluation',
                                     'tasks':len(records), 'all_verified':success, 'records':records},
                                    ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    return 0 if success else 1


if __name__ == '__main__': sys.exit(main())
