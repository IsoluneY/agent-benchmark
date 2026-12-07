"""Check exact exported bytes, commit local evidence, and refresh deliverables. No push/API."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT)


def main():
    docs = ROOT/'docs/members/wutian'
    manifest = json.loads((docs/'baseline-runs.json').read_text(encoding='utf-8'))
    summary = json.loads((docs/'live-baseline-summary.json').read_text(encoding='utf-8'))
    audit = json.loads((docs/'live-evidence-audit.json').read_text(encoding='utf-8'))
    assert len(manifest['runs'])==10 and summary['counts']['exported_tasks']==10
    assert audit['all_checks_passed']
    paths = ['.gitattributes','tools/wutian_finalize_live.py','tools/wutian_latex.py',
             'tools/wutian_release_live.py','docs/members/wutian','tasks/README.md']
    paths += ['tasks/'+row['id']+'/README.md' for row in manifest['runs']]
    paths += [row['shared_result'] for row in manifest['runs']]
    for base in [docs,ROOT/'tools']:
        for file in base.rglob('*'):
            if file.is_file() and '__pycache__' not in file.parts and file.suffix in {'.py','.md','.json','.tex'}:
                file.write_bytes(file.read_bytes().replace(b'\r\n',b'\n'))
    subprocess.run(['git','add','--',*paths],cwd=ROOT,check=True)
    subprocess.run(['git','diff','--cached','--check','--','.',':(exclude)results/**'],cwd=ROOT,check=True)
    checked=0
    for row in manifest['runs']:
        for file in (ROOT/row['shared_result']).rglob('*'):
            if file.is_file():
                name=file.relative_to(ROOT).as_posix()
                assert git('show',':'+name)==file.read_bytes(),name
                checked+=1
    assert checked==audit['summary']['exported_files']==116
    print('All 116 audited exported files preserved exactly in Git index.',flush=True)
    if git('diff','--cached','--name-only').strip():
        subprocess.run(['git','commit','--quiet','-m',"Record Wutian's ten live Pi/DeepSeek baseline results"],cwd=ROOT,check=True)
    print(git('log','-1','--format=%h %s').decode().strip(),flush=True)
    assert not git('status','--porcelain')
    from wutian_package import main as package
    package()
    patch=ROOT.parent/'241880362_吴阗_作业三_个人10题.patch'
    patch.write_bytes(git('format-patch','--stdout','origin/main..HEAD'))
    archive_path=ROOT.parent/'241880362_吴阗_作业三_个人10题.zip'
    with zipfile.ZipFile(archive_path) as archive:
        assert archive.testzip() is None
        saved=json.loads(archive.read('agent-benchmark/docs/members/wutian/baseline-runs.json'))
        assert len(saved['runs'])==10
        for row in saved['runs']:
            prefix='agent-benchmark/'+row['shared_result']+'/'
            for name in ['config.json','result.json','score.json','requests.json','prompt.md','trace.jsonl.gz','stderr.txt']:
                assert prefix+name in archive.namelist(),prefix+name
        assert 'agent-benchmark/docs/members/wutian/latex/main.tex' in archive.namelist()
    print('Verified submission ZIP: ten complete live bundles, updated report and patch.',flush=True)
    print('ZIP SHA256:',hashlib.sha256(archive_path.read_bytes()).hexdigest(),flush=True)


if __name__=='__main__':main()
