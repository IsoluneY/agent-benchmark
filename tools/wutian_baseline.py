"""Run and export the ten tasks using the unchanged shared Pi/DeepSeek configuration.

Never silently retries a model failure. Run IDs and failures remain in the manifest.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from benchmark.credentials import environment_key, saved_key

DOCS = ROOT / 'docs/members/wutian'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--task', help='Run only this personal task ID; default all ten.')
    parser.add_argument('--new-attempt', action='store_true', help='Explicitly preserve and append a new attempt even if an earlier run exists.')
    args = parser.parse_args()
    ids = [t['id'] for t in json.loads((DOCS / 'task-selection.json').read_text(encoding='utf-8'))['tasks']]
    if args.task:
        if args.task not in ids: raise SystemExit('Unknown personal task ID')
        ids = [args.task]
    if not (environment_key() or saved_key()):
        raise SystemExit('DeepSeek credentials missing. In your own terminal run: python -X utf8 bench.py auth set')
    manifest_path = DOCS / 'baseline-runs.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {
        'scope':'actual shared-config Pi/DeepSeek live runs only; no old Codex pilot scores', 'runs':[]}
    for task_id in ids:
        old = [r for r in manifest['runs'] if r['id'] == task_id]
        if old and not args.new_attempt:
            print(task_id + ': existing run retained; use --new-attempt only for an explained follow-up')
            continue
        prior = set((ROOT / 'runs').glob('*')) if (ROOT / 'runs').exists() else set()
        command = [sys.executable,'-X','utf8','bench.py','baseline',task_id]
        print('Running ' + task_id, flush=True)
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        if result.stdout:
            print(result.stdout, end='', flush=True)
        if result.stderr:
            print(result.stderr, end='', file=sys.stderr, flush=True)
        created = sorted(set((ROOT / 'runs').glob('*')) - prior)
        candidates = []
        for directory in created:
            config_path = directory / 'config.json'
            if config_path.exists():
                config = json.loads(config_path.read_text(encoding='utf-8'))
                if config.get('mode') == 'live' and config['task']['id'] == task_id:
                    candidates.append(directory)
        if len(candidates) != 1:
            # A failure before config.json is written is still an actual invocation.
            # Preserve it without treating it as a request to the real model.
            directories = [p for p in created if p.is_dir() and task_id in p.name]
            directory = directories[0] if len(directories) == 1 else None
            result_path = directory / 'result.json' if directory else None
            entry_result = json.loads(result_path.read_text(encoding='utf-8')) if result_path and result_path.exists() else {'status':'entry_error','score':None}
            manifest['runs'].append({
                'id':task_id, 'run':directory.relative_to(ROOT).as_posix() if directory else None,
                'baseline_exit_code':result.returncode,
                'recorded_utc':datetime.now(timezone.utc).isoformat(), 'result':entry_result,
                'entry_stdout':result.stdout, 'entry_stderr':result.stderr,
                'export_exit_code':None, 'shared_result':None,
                'evidence_issue':'No unique live config was created; this is not counted as a valid live model run.'})
            manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
            raise SystemExit('Setup/entry failure preserved in baseline-runs.json. Inspect runs/ before an explicit new attempt.')
        directory = candidates[0]
        result_path = directory / 'result.json'
        record = {'id':task_id, 'run':directory.relative_to(ROOT).as_posix(),
                  'baseline_exit_code':result.returncode, 'recorded_utc':datetime.now(timezone.utc).isoformat(),
                  'result':json.loads(result_path.read_text(encoding='utf-8')) if result_path.exists() else None}
        export = subprocess.run([sys.executable,'-X','utf8','bench.py','export',str(directory)], cwd=ROOT)
        record['export_exit_code'] = export.returncode
        record['shared_result'] = f'results/{task_id}/{directory.name}' if export.returncode == 0 else None
        manifest['runs'].append(record)
        manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
        # A provider or infrastructure fault affects comparability; preserve it and stop.
        if result.returncode == 2 or export.returncode:
            raise SystemExit('Live run infrastructure/export fault preserved. Inspect evidence before an explicit new attempt.')
    return 0


if __name__ == '__main__': sys.exit(main())
