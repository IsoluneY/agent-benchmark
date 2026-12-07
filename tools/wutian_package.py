"""Package this member's contribution plus the upstream framework for offline review."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    output = ROOT.parent / '241880362_吴阗_作业三_个人10题.zip'
    tracked = subprocess.check_output(['git','ls-files','-z'], cwd=ROOT).decode('utf-8').split('\0')
    untracked = subprocess.check_output(['git','ls-files','--others','--exclude-standard','-z'], cwd=ROOT).decode('utf-8').split('\0')
    names = sorted(set(name for name in tracked+untracked if name))
    forbidden = {'node_modules','runs','.git','.local','.cache','__pycache__'}
    names = [name for name in names if not forbidden.intersection(Path(name).parts)
             and (ROOT/name).is_file() and not (ROOT/name).is_symlink()]
    checksums = ''.join(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()+'  '+name+'\n' for name in names)
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
        for name in names: archive.write(ROOT/name,'agent-benchmark/'+name)
        archive.writestr('agent-benchmark/SHA256SUMS-personal.txt',checksums)
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        selection=json.loads((ROOT/'docs/members/wutian/task-selection.json').read_text(encoding='utf-8'))
        for task in selection['tasks']:
            assert 'agent-benchmark/tasks/'+task['id']+'/prompt.md' in archive.namelist()
        for row in checksums.splitlines():
            digest,name=row.split('  ',1)
            assert hashlib.sha256(archive.read('agent-benchmark/'+name)).hexdigest()==digest
    output.with_suffix('.zip.sha256').write_text(hashlib.sha256(output.read_bytes()).hexdigest()+'  '+output.name+'\n',encoding='utf-8')
    print('Packaged',len(names),'files:',output)


if __name__ == '__main__': main()
